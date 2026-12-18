"""Match privately saved assistant proposals to the same local creation requests."""

from backronym import Request
from backronym.shortlist import session_shortlist, specification, validate_names
from tools.first_batches import _checked_batch, _inputs


_FIELDS = {"id", "target", "description", "max_internal"}
_CAP = 3


def _check_size(drafts):
    if not isinstance(drafts, list) or len(drafts) > _CAP:
        raise ValueError("Compare at most three drafts per first attempt.")


def _reference(req, entry):
    if not _FIELDS <= entry.keys():
        raise ValueError("Record the original brief, target and spelling limit for every assistant attempt.")
    original = specification(Request(entry["target"], entry["description"], max_internal=entry["max_internal"]))
    if original != req:
        raise ValueError("The assistant and local requests differ.")

    reply = {k: v for k, v in entry.items() if k not in _FIELDS}
    if reply.get("failed") is True:
        _, drafts, *_ = _checked_batch(req, reply)
        _check_size(drafts)
        return reply
    if reply.keys() != {"proposals"}:
        raise ValueError("Supply the first assistant proposals or record a failed attempt.")

    proposals = reply["proposals"]
    _check_size(proposals)
    checked = session_shortlist(dict(target=req.target, max_internal=req.max_internal, proposals=proposals))
    # Preserve every draft, including spelling misses. Only the first surviving
    # spelling of each name needs a grade in the comparison format.
    drafts = [p["phrase"] for p in proposals]
    _, names = validate_names(req, drafts)
    ratings = {}
    for item in proposals:
        name = " ".join(item["phrase"].split())
        ratings.setdefault(name, {k: v for k, v in item.items() if k != "phrase"})
    batch = dict(drafts=drafts, grades=[ratings[n] for n in names])
    _, _, passed, valid, ranked = _checked_batch(req, batch)
    counts = dict(returned=len(drafts), passed=passed, distinct=len(valid),
                  ranked=len(ranked), shown=len(ranked[:req.limit]))
    if counts != checked["counts"] or ranked[:req.limit] != checked["suggestions"]:
        raise ValueError("Converted assistant batch differs from the Skill checker.")
    return batch


def with_assistant(rows: list[dict], attempts: list[dict]) -> list[dict]:
    """Add one saved assistant attempt per ID before preparing blind forms. No model calls."""
    if not isinstance(rows, list) or not rows or not isinstance(attempts, list) or len(rows) != len(attempts):
        raise ValueError("Supply one assistant attempt per local request.")
    saved = {}
    for entry in attempts:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or entry["id"] in saved:
            raise ValueError("Supply unique assistant request IDs.")
        saved[entry["id"]] = entry

    paired = []
    for row in rows:
        req, systems = _inputs(row, "description")
        if "assistant" in systems or systems.keys() != rows[0]["systems"].keys():
            raise ValueError("Supply the same local systems and reserve the assistant label.")
        for batch in systems.values():
            _, drafts, *_ = _checked_batch(req, batch)
            _check_size(drafts)
        entry = saved.pop(row["id"], None)
        if entry is None:
            raise ValueError("Match each request ID exactly once.")
        paired.append(dict(row, systems={**systems, "assistant": _reference(req, entry)}))
    return paired
