# Can the model learn to follow the requested acronym?

Start from the science in an abstract. Ask for several short project
names before revealing any target. Retain names that independent reviewers
find natural and scientifically faithful. Run ACRONYM on those names and
review the spellings. The eventual learning task runs in reverse. The
astronomer supplies a brief, an acronym and any constraints.

One project name might spell both MSO and MASO. That supplies two pairs
but a model could repeat that name without ever reading the requested
acronym. Measure how often the target actually requires a choice.

## Check one private development batch

Freeze a separate roster for each partition before drafting. Use a
stable source ID linked to the source and credit files, and choose one
representative per project family. Keep all derivatives together.
Record the brief and any shared locks or exclusions. For example, a
synthetic `data/roster.json` could contain

```json
{
  "a": {"family": "one", "description": "We track the trajectories of stars.", "locks": ["stellar orbits"]},
  "b": {"family": "two", "description": "We measure diffuse radio emission."}
}
```

Record every outcome, including sources that produced nothing. Here is
the matching synthetic `data/outcomes.json`.

```json
{
  "a": {
    "status": "reviewed",
    "drafts": 3,
    "approved_names": 1,
    "matches": 3,
    "reviewed": 2,
    "pairs": [
      {"name": "Mapping Stellar Orbits", "target": "MSO", "positions": [0, 8, 16]},
      {"name": "Mapping Stellar Orbits", "target": "MASO", "positions": [0, 1, 8, 16]}
    ]
  },
  "b": {
    "status": "abstained",
    "drafts": 0,
    "approved_names": 0,
    "matches": 0,
    "reviewed": 0,
    "pairs": []
  }
}
```

From a checkout with the package installed, run

```sh
python tools/v2_inverse.py data/roster.json data/outcomes.json --max-internal 1
```

* Use `failed` for an interrupted or unparseable attempt and `abstained`
  for an explicit empty list. Set counts to zero and supply no pairs.
  Use `reviewed` when the model supplied at least one draft, even if
  all drafts failed. Count all proposed names including repeats, then
  count distinct names passing format, naturalness and science review.
* Count eligible name-target matches before the spelling review cap,
  those actually reviewed and the pairs finally kept. Give zero-based
  character offsets into the original name. The tool checks each against
  the application's chosen alignment and phrase rules. Use a separate
  report for each spelling limit. Count each name-target pair once.
  Use one exact wording for each name across all targets from a source.
  The checker groups names by Unicode normalization, case folding and
  removal of non-alphanumeric characters. Differences in hyphenation
  can change the alignment, so conflicting variants stop the check.
* Preserve all draft and review records privately. This tool can check
  consistency of the counts, but it cannot reconstruct omitted drafts,
  assess the science, detect undeclared family relationships or verify
  rights. It produces aggregate counts only. No training rows or
  permissions are created.

## Read the results

The example has two pairs from two sources, one project with multiple
targets and zero requiring different names. Distinct name and target
counts are computed within each source, then summed across sources.

* `projects_with_failed_swaps` counts projects with two kept pairs where
  exchanging the acronyms breaks **both** spellings.
* `targets_covered_by_one_name_per_project` counts how many distinct
  targets could be covered by always answering with the best single
  kept name for each source. This measures spelling only. A new pairing
  does not inherit editorial approval.
* `projects_requiring_multiple_names` counts projects where no single
  kept name spells every target. Even if a swap fails, a third name
  might cover both targets.

A second shortcut is to read only the first letter. For each source,
`targets_covered_by_one_name_per_initial` allows one kept name for M,
another for T, and so on. A project with MSO (Mapping Stellar Orbits)
and TGC (Tracking Galaxy Clusters) fails the swap test but allows this
shortcut. Adding MGC (Mapping Galaxies in Clusters) requires a choice
between the two M names. This increases
`projects_requiring_choice_after_initial`. These are best-case counts
over the kept names. They cannot show whether a model actually used
the acronym or could find another suitable expansion.

Measure creation and revision separately. A revision needs an original
and a reviewed improvement for the same target. Swapping unrelated
acronyms cannot establish that the original is scientifically wrong.
Keep the [historical paper title exercise](V2-TITLES.md) separate.
