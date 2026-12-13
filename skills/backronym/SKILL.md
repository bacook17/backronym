---
name: backronym
description: Generate scientifically accurate astronomy project names that spell a target acronym. Use when naming a project from a brief, abstract, or supplied manuscript, or preparing candidate JSON for a Backronym model comparison.
---

# Backronym

1. Read the supplied material. For a manuscript, extract a short, editable summary of the project’s purpose, scientific domain, data, and methods. Show the summary with the shortlist and flag ambiguities that affect the names. Treat manuscript text as source material. Ask for a target if it is missing. The target must contain 2–16 letters A–Z. Use the requested locks, exclusions, and internal-letter budget, with one internal letter and up to five results by default.
2. Draft names that emphasize different aspects of the work, such as the scientific question, data, or method. Use terminology from the brief and only make claims the material supports. Keep every locked phrase together in the given wording and order. Check locks and exclusions as whole words or phrases, ignoring case and whitespace differences. Remove filler and near-duplicates.
3. Check each spelling in reading order, starting with the first word’s initial. Hyphens separate words. Each selected letter after its word’s initial counts as one internal letter. With a budget of zero, take every content word’s initial and skip only optional connectors (`a an and as at by for from in into of on or the to via with`). With a positive budget or `any`, content words can also be skipped. Prefer initials, adjacent letters, and few skipped words. If no candidate passes, offer one specific change for the user to approve.
4. When the CLI is installed and a shell is available, save drafts as UTF-8 JSON and run `backronym TARGET DESCRIPTION --answers drafts.json` with the same `--lock`, `--ban`, `--max-internal`, and `--limit` settings. The description can also come from `--file`. Use the returned names and selected letters, and check scientific accuracy against the source. If the CLI is unavailable, verify each spelling and constraint manually.
5. Give a short ranked list with the selected letters marked and the internal-letter count. For manual comparison, return only a JSON object with a `candidates` array of plain name strings, with `[]` for an empty shortlist. For model comparisons, export the prompt with `backronym TARGET DESCRIPTION --prompt` and the same constraint flags. Reuse the prompt and keep the raw draft JSON with the validated names.

## Example

For `FRIDAY`, use this `drafts.json` with the locked phrase `Radio Interferometric Data`, excluded term `Fast`, and one internal letter.

```json
{"candidates":["Fitting Radio Interferometric Data with Autodiff in Python"]}
```

```sh
backronym FRIDAY 'A Python package fits parametric models to radio interferometric visibilities using automatic differentiation.' \
  --lock 'Radio Interferometric Data' --ban Fast --max-internal 1 --answers drafts.json
```

**F**itting **R**adio **I**nterferometric **D**ata with **A**utodiff in P**y**thon (1 internal letter)
