"""Prepare separate V2 inputs and evaluate saved first attempts, entirely offline."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re

from backronym import Request, hosted
from backronym.align import _WORD, align, matches_constraints
from backronym.verification import validate
from backronym._payload import _response_format, allow_skips
from backronym._replay import _line
from backronym.review import _unique_keys
from v2_initials import constrained_schema
from v2_naming import _normalized, messages, training_rows
from v2_progress import digest


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NAMING = EXAMPLES / "v2" / "naming.json"
PROJECTS = EXAMPLES / "v2" / "projects.json"
REFERENCE = EXAMPLES / "quality" / "reviews.json"
DEMONSTRATIONS = ("CATS", "SKY", "MOON", "MAP")
REASONS = ("invalid_phrase", "first_letter", "letter_order", "spelling_limit",
           "missing_lock", "excluded_term")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)


def worked_examples(projects):
    """Reuse checked public exchanges, omitting their target-specific instructions."""
    pairs = {}
    for row in naming_rows(NAMING, projects):
        _, user, assistant = row["messages"]
        target = json.loads(user["content"])["target"]
        if target in pairs:
            raise ValueError("Ambiguous demonstration target.")
        pairs[target] = (user, assistant)
    return [message for target in DEMONSTRATIONS for message in pairs[target]]


def prompts(projects, *, demonstrations=False, initials=False):
    """Freeze the conversation, including instructions, before comparing runs."""
    cases = {project["target"]: messages(project) for project in projects}
    if not cases or len(cases) != len(projects):
        raise ValueError("Need a nonempty suite with unique targets.")
    # The limit changes which titles an editor sees. Schema field order affects
    # constrained decoding, so include it explicitly even in a sorted digest.
    rules = {p["target"]: {"limit": p.get("limit", 5),
             "schema": _response_format("original" in p)["json_schema"]["schema"]}
             for p in projects}
    ordered_rules = json.dumps(rules, separators=(",", ":"))
    base = digest([cases, ordered_rules])
    if initials:
        if demonstrations or projects != load(PROJECTS):
            raise ValueError("Initials experiment requires the unmodified public development projects.")
        for project in projects:
            rule = rules[project["target"]]
            rule["schema"] = constrained_schema(rule["schema"], project)
        ordered_rules = json.dumps(rules, separators=(",", ":"))
    examples = worked_examples(projects) if demonstrations else []
    if examples:
        cases = {key: [system, *examples, user] for key, (system, user) in cases.items()}
    mode = "initials" if initials else ("demonstrations" if examples else "plain")
    prompt = {"mode": mode,
              "messages_sha256": digest(cases), "examples_sha256": digest(examples) if examples else None,
              "base_suite_sha256": base}
    return {"suite_sha256": digest([cases, ordered_rules]), "cases": cases, "rules": rules,
            "prompt": prompt}


def development_projects():
    projects = [*load(PROJECTS), *(row["project"] for row in load(REFERENCE))]
    projects.extend(load(p)["project"] for p in (EXAMPLES / "hosted").glob("*.json"))
    return projects


def evaluation_projects(path):
    """Reject aliases and accidental reuse of the development projects."""
    projects = load(path)
    if not isinstance(projects, list) or not projects or not all(isinstance(p, dict) for p in projects):
        raise ValueError("Expected a nonempty array of evaluation projects.")
    targets, descriptions, titles = set(), set(), set()
    if path.resolve() != PROJECTS.resolve():
        known = development_projects()
        for example in load(NAMING):
            known.append(example["project"])
            titles.update(_normalized(row["phrase"]) for row in example["reply"]["reviews"])
        titles.update(_normalized(p["original"]) for p in known if p.get("original"))
        targets.update(_normalized(p["target"]) for p in known)
        descriptions.update(_normalized(p["description"]) for p in known)
    for project in projects:
        messages(project)
        target, brief = (_normalized(project[key]) for key in ("target", "description"))
        if not brief or target in targets or brief in descriptions:
            raise ValueError("Evaluation target or brief already used or empty.")
        if "original" in project:
            original = _normalized(project["original"])
            if not original or original in titles:
                raise ValueError("A held-out original is empty or already used.")
            titles.add(original)
        targets.add(target)
        descriptions.add(brief)
    return projects


def naming_rows(naming, projects):
    return training_rows(naming, [*development_projects(), *projects])


def prepare(directory, naming, projects_path=PROJECTS):
    projects = evaluation_projects(projects_path)
    suite = prompts(projects)
    rows = naming_rows(naming, projects)
    template = {"suite_sha256": suite["suite_sha256"], "stage": "", "checkpoint": "",
                "replies": dict.fromkeys(suite["cases"])}
    directory.mkdir(parents=True, exist_ok=False)
    with (directory / "naming.jsonl").open("x", encoding="utf-8", newline="\n") as output:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=output)
    for name, data in (("prompts", suite), ("run", template)):
        (directory / f"{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"training_examples": len(rows), "training_sha256": digest(rows),
            "evaluation_projects": len(projects), "suite_sha256": suite["suite_sha256"]}


def mechanical_checks(request, reviews, *, original=None):
    """Count passes by normalized title and failures by possibly overlapping reasons."""
    req = validate(request)
    creation = allow_skips(req, original)
    counts = Counter(dict.fromkeys(REASONS, 0))
    passes = Counter()
    for item in reviews:
        raw = item.get("phrase") if isinstance(item, dict) else None
        phrase = _line(raw, 256) if isinstance(raw, str) and len(raw) <= 256 else ""
        reasons = []
        if not phrase:
            reasons.append("invalid_phrase")
        else:
            first = _WORD.search(phrase)
            if first is None:
                reasons.append("invalid_phrase")
            elif first[0][0].upper() != req.target[0]:
                reasons.append("first_letter")
            elif align(req.target, phrase, req.max_internal, allow_skips=creation) is None:
                reasons.append("letter_order" if align(req.target, phrase) is None else "spelling_limit")
            if not matches_constraints(phrase, req.locks, ()):
                reasons.append("missing_lock")
            if not matches_constraints(phrase, (), req.banned):
                reasons.append("excluded_term")
        counts.update(reasons)
        if not reasons:
            passes[phrase.casefold()] += 1
    return passes, counts


def evaluate(projects, run, judgments=None):
    """Count empty and invalid attempts against project coverage. Never retry."""
    settings = run.get("settings")
    if isinstance(settings, dict) and "reset_before_project" in settings:
        if type(settings["reset_before_project"]) is not bool:
            raise ValueError("Expected a boolean context reset setting.")
    prompt = run.get("prompt", {})
    if not isinstance(prompt, dict):
        raise ValueError("Invalid prompt metadata.")
    if "template" in run or "prompt_tokens_sha256" in run:
        template = run.get("template")
        if (run["stage"] == "frontier" or not isinstance(template, dict)
                or template.get("enable_thinking") is not False
                or not isinstance(template.get("transformers"), str) or not template["transformers"]
                or not all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h) for h in (
                    template.get("template_sha256"), template.get("gguf_template_sha256"),
                    template.get("backend_sha256"), run.get("prompt_tokens_sha256")))):
            raise ValueError("Invalid matched template fingerprints.")
    initials = prompt.get("mode") == "initials"
    suite = prompts(projects, demonstrations=prompt.get("mode") == "demonstrations", initials=initials)
    if initials:
        hashes = run.get("grammar_sha256")
        if (run["stage"] == "frontier" or not isinstance(hashes, dict)
                or hashes.keys() != suite["cases"].keys()
                or not all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h) for h in hashes.values())):
            raise ValueError("Record every local initials grammar fingerprint.")
    elif "grammar_sha256" in run:
        raise ValueError("Unexpected initials grammar fingerprints.")
    # Older plain recordings have only the complete suite hash.
    if (run["suite_sha256"] != suite["suite_sha256"]
            or ("prompt" in run and prompt != suite["prompt"])):
        raise ValueError("The evaluation prompts have changed.")
    if run["stage"] not in ("base", "astronomy", "naming", "combined", "frontier"):
        raise ValueError("Unknown experiment stage.")
    if not isinstance(run["checkpoint"], str) or not run["checkpoint"].strip():
        raise ValueError("Identify the model and revision.")
    replies = run["replies"]
    if not isinstance(replies, dict) or replies.keys() != suite["cases"].keys():
        raise ValueError("Record every target once. Use null for failed attempts.")
    totals = Counter(dict.fromkeys(("returned", "passed", "distinct", "original_copies", "distinct_new", "ranked", "shown",
                                    "errors", "empty", "with_results"), 0))
    cases = {}
    originals = {"flagged": 0, "accepted": 0, "unassessed": 0}
    reasons = Counter(dict.fromkeys(REASONS, 0))
    reviewed = kept = first = useful = 0
    for project in projects:
        fields = dict(project)
        original = fields.pop("original", None)
        target = fields["target"]
        try:
            result = hosted.replay(Request(**fields), replies[target], original=original)
        except hosted.HostedError:
            cases[target] = {"status": "error", "titles": []}
            totals["errors"] += 1
            originals["unassessed"] += original is not None
            continue
        counts = result["counts"]
        passes, issues = mechanical_checks(
            Request(**fields), replies[target]["reviews"], original=original,
        )
        if sum(passes.values()) != counts["passed"] or len(passes) != counts["distinct"]:
            raise ValueError("Mechanical diagnostics disagree with application replay.")
        copies = passes[result["original"]["phrase"].casefold()] if original is not None else 0
        counts = dict(counts, original_copies=copies, distinct_new=len(passes) - int(copies > 0))
        reasons.update(issues)
        totals.update(counts)
        totals["empty"] += counts["returned"] == 0
        titles = [row["phrase"] for row in result["suggestions"]]
        totals["with_results"] += bool(titles)
        cases[target] = {"status": "shown" if titles else "no_results",
                         "counts": counts, "titles": titles}
        if original is not None:
            # Spelling failures also suppress the score. Inspect the actual
            # scientific verdict separately, even for an excluded word.
            assessment = replies[target].get("original")
            verdict = assessment.get("faithful") if isinstance(assessment, dict) else None
            status = "flagged" if verdict is False else "accepted" if verdict is True else "unassessed"
            originals[status] += 1
            cases[target]["original"] = status
        if judgments is not None:
            decisions = []
            for title in titles:
                votes = judgments[target]["votes"][title]
                if (judgments[target]["project"] != project or not isinstance(votes, list)
                        or len(votes) != 2 or any(v not in ("keep", "edit", "reject") for v in votes)):
                    raise ValueError("Need two independent decisions per displayed title.")
                decisions.append(votes == ["keep", "keep"])
            reviewed += len(titles)
            kept += sum(decisions)
            first += bool(decisions and decisions[0])
            useful += any(decisions)
    totals["projects"] = len(projects)
    totals["discarded"] = totals["returned"] - totals["passed"]
    totals["repeats"] = totals["passed"] - totals["distinct"]
    return {"stage": run["stage"], "checkpoint": run["checkpoint"],
            **({"grammar_sha256": run["grammar_sha256"]} if initials else {}),
            **({k: run[k] for k in ("template", "prompt_tokens_sha256")} if "template" in run else {}),
            "prompt": suite["prompt"], "settings": run.get("settings"), "runtime": run.get("runtime"),
            "suite_sha256": suite["suite_sha256"], "run_sha256": digest(run),
            "totals": dict(totals), "discard_reasons": dict(reasons),
            "originals": originals, "cases": cases,
            "review": None if judgments is None else {
                "reviewed": reviewed, "kept": kept, "top_kept": first, "any_kept": useful}}


def check_stages(local):
    """Hold inference conditions fixed while comparing different model weights."""
    if len({r["stage"] for r in local}) < 2:
        return
    checkpoints = {}
    for report in local:
        identity = report["checkpoint"].strip().casefold()
        if checkpoints.setdefault(identity, report["stage"]) != report["stage"]:
            raise ValueError("Different stages need distinct checkpoint identifiers.")

    for field in ("settings", "runtime", "grammar_sha256"):
        if len({digest(r.get(field)) for r in local}) != 1:
            raise ValueError(f"Stage comparison requires matching local {field}.")
    settings = local[0]["settings"]
    if (not isinstance(settings, dict) or settings.get("reset_before_project") is not True
            or type(settings.get("seed")) is not int
            or type(settings.get("max_tokens")) is not int or settings["max_tokens"] < 1
            or type(settings.get("temperature")) not in (int, float)
            or settings["temperature"] < 0
            or (isinstance(settings["temperature"], float) and not math.isfinite(settings["temperature"]))):
        raise ValueError("Stage comparison needs a reset per project, seed, output cap and temperature.")

    runtime = local[0]["runtime"]
    if not isinstance(runtime, dict) or type(runtime.get("context")) is not int or runtime["context"] < 1:
        raise ValueError("Stage comparison needs a recorded runtime and context length.")
    if "llama_cpp" in runtime:
        if (not isinstance(runtime["llama_cpp"], str) or not runtime["llama_cpp"].strip()
                or not re.fullmatch("[0-9]+", str(runtime.get("gguf_file_type")))
                or not all(re.fullmatch("[0-9a-f]{64}", r["checkpoint"]) for r in local)):
            raise ValueError("Record the llama_cpp version, GGUF file type and checkpoint SHA-256.")
    elif not all(isinstance(runtime.get(k), str) and runtime[k].strip()
                 for k in ("engine", "version", "precision")):
        raise ValueError("Record the local engine, version and precision.")


def check_comparison(reports, compare_prompts, *, compare_initials=False):
    modes = [report["prompt"]["mode"] for report in reports]
    local = [r for r in reports if r["stage"] != "frontier"]
    reset_modes = {r["settings"].get("reset_before_project") if isinstance(r.get("settings"), dict)
                   else None for r in local}
    if len(reset_modes) > 1:
        raise ValueError("Use matching local context reset settings.")
    if len({digest(r.get("template")) for r in local}) > 1:
        raise ValueError("Use matching local chat templates.")
    if not compare_prompts and len({r.get("prompt_tokens_sha256") for r in local}) > 1:
        raise ValueError("Use matching local prompt tokens.")
    if not compare_prompts and not compare_initials:
        if len(set(modes)) > 1:
            raise ValueError("Use --compare-prompts or --compare-initials for different modes.")
        check_stages(local)
        return
    treatment = "initials" if compare_initials else "demonstrations"
    if modes != ["plain", treatment]:
        raise ValueError(f"Supply a plain local run followed by one with {treatment}.")
    plain, augmented = reports
    if (plain["prompt"]["base_suite_sha256"] != augmented["prompt"]["base_suite_sha256"]
            or (compare_initials and plain["prompt"]["messages_sha256"] != augmented["prompt"]["messages_sha256"])):
        raise ValueError("Mismatched evaluation projects or messages.")
    for field in ("stage", "checkpoint", "settings", "runtime"):
        if digest(plain[field]) != digest(augmented[field]):
            raise ValueError(f"Prompt comparison requires the same {field}.")
    for field, required in (("settings", ("temperature", "max_tokens", "seed")),
                            ("runtime", ("llama_cpp", "context"))):
        recorded = plain[field]
        if not isinstance(recorded, dict) or any(recorded.get(k) is None for k in required):
            raise ValueError(f"Prompt comparison requires recorded local {field}.")
    if plain["stage"] == "frontier" or not re.fullmatch("[0-9a-f]{64}", plain["checkpoint"]):
        raise ValueError("Prompt comparison requires a local checkpoint SHA-256.")


def verdict_counts(projects, result, key):
    """Audit scientific judgments separately from whether a title spells the word."""
    expected = {p["target"] for p in projects if "original" in p}
    base = result.get("prompt", {}).get("base_suite_sha256", result["suite_sha256"])
    if (not isinstance(key, dict) or key.get("suite_sha256") != base
            or not isinstance(key.get("faithful"), dict) or key["faithful"].keys() != expected
            or any(type(v) is not bool for v in key["faithful"].values())):
        raise ValueError("Need an independent boolean verdict per original for this exact suite.")
    counts = {"correct_accept": 0, "correct_flag": 0, "false_alarm": 0, "missed_error": 0,
              "unassessed": 0, "total": len(expected)}
    for target, faithful in key["faithful"].items():
        status = result["cases"][target].get("original")
        if status == "accepted":
            counts["correct_accept" if faithful else "missed_error"] += 1
        elif status == "flagged":
            counts["false_alarm" if faithful else "correct_flag"] += 1
        else:
            counts["unassessed"] += 1
    return counts


def blind(projects, results):
    """Pool distinct titles across runs without model names, scores or rank order."""
    packet = {}
    for project in projects:
        target = project["target"]
        titles = {title for result in results for title in result["cases"][target]["titles"]}
        packet[target] = {"project": project, "votes": {t: [] for t in sorted(titles)}}
    return packet


def demo():
    """Replay historical assistant trials, without claiming they used today's prompt."""
    rows = load(REFERENCE)
    projects = [row["project"] for row in rows]
    judgments = {
        row["project"]["target"]: {"project": row["project"],
            "votes": {name: [v[0] for v in votes] for name, votes in row["judgments"].items()}}
        for row in rows
    }
    reports = []
    for label in ("A", "B"):
        run = {"stage": "frontier", "checkpoint": f"historical simulation {label}",
               "suite_sha256": prompts(projects)["suite_sha256"],
               "replies": {row["project"]["target"]: row["responses"][label] for row in rows}}
        report = evaluate(projects, run, judgments)
        del report["prompt"]  # The historical conversations predate the recorded modes.
        reports.append(report)
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("prepare", help="write naming rows and held-out prompts separately")
    build.add_argument("directory", type=Path)
    build.add_argument("--naming", type=Path, default=NAMING)
    commands.add_parser("demo", help="replay two recorded assistant simulations")
    score = commands.add_parser("compare", help="evaluate saved runs on exactly the same briefs")
    score.add_argument("runs", type=Path, nargs="+")
    pairing = score.add_mutually_exclusive_group()
    pairing.add_argument("--compare-initials", action="store_true",
                         help="compare matching local runs with and without an initials grammar")
    pairing.add_argument("--compare-prompts", action="store_true",
                       help="compare matched local runs, plain first and then demonstrations")
    for command in (score, build):
        command.add_argument("--projects", type=Path, default=PROJECTS, help="local evaluation suite")
    score.add_argument("--verdicts", type=Path, help="independent scientific key for original titles")
    options = score.add_mutually_exclusive_group()
    options.add_argument("--blind", action="store_true", help="emit a blank independent review packet")
    options.add_argument("--votes", type=Path, help="completed review packet")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.directory, args.naming, args.projects)
        elif args.command == "demo":
            result = demo()
        else:
            if args.blind and args.verdicts:
                parser.error("Keep the answer key out of the blind review step.")
            projects = evaluation_projects(args.projects)
            votes = load(args.votes) if args.votes else None
            if args.votes and not isinstance(votes, dict):
                raise ValueError("Supply a completed review packet.")
            result = [evaluate(projects, load(path), votes) for path in args.runs]
            check_comparison(result, args.compare_prompts, compare_initials=args.compare_initials)
            if args.verdicts:
                key = load(args.verdicts)
                for report in result:
                    report["original_accuracy"] = verdict_counts(projects, report, key)
            if args.blind:
                result = blind(projects, result)
    except (ValueError, TypeError, OSError, KeyError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
