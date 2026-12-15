# Where did the naming examples come from?

**13 December 2026.** All 30 prepared conversations could be rebuilt from
two source files. We found no record documenting private model training
permission for either group. Keep them as development fixtures while
that question is open. This is an inventory of available evidence, not
a determination that any particular use is prohibited.

| Source in the preparation workspace | Conversations | What we verified |
| --- | ---: | --- |
| `examples/v2/naming.json` | 6 | Matches the original file in `5369e9d`. The commit identifies the source file. It does not establish independent authorship. |
| `data/naming-revised.json` | 24 | AI-assisted examples from two private drafts and subsequent revisions. Thirteen complete cases match an earlier draft, seven more retain the same project with changed answers, and four have a different project. |

The [MIT notice](../README.md#license) covers the project software and
documentation. Check the terms governing the creation and intended use
of these examples separately. The [pilot options](V2-PILOT.md) describe
the question about AI outputs. For a new independent contribution,
keep the author's permission with the source, including the covered
examples, allowed uses and any restrictions on derivatives or sharing.
A private experiment and distribution of a model may have different
conditions. Keep evaluation responses out of the sources.

## Can we use the AI-assisted examples?

**Unresolved.** The [OpenAI consumer terms](https://openai.com/policies/terms-of-use/)
assign output ownership to the user to the extent allowed by law. They
also restrict using output to develop competing models. The
[services agreement](https://openai.com/policies/services-agreement/)
for business customers has a similar restriction in section 3.3(e).
Its defined exceptions address certain internal categorization
models and customization of models through specified OpenAI services.
Neither gives clear permission for training a downloadable,
generative astronomy model. We checked both texts on 13 December
2026. Each listed an effective date of 1 January 2026.

The applicable agreement and whether this project would compete still
need to be determined. Do not assume either prohibition or permission
from the software license, a subscription tier or the intention to
release for free. For an independent route, collect original human
briefs, proposed titles, corrections and judgments under a documented
grant covering the intended use. Keep the AI-assisted fixtures for
development while their status is open. Review even the six repository
examples before use.

## Reproduce the audit offline

Install the checkout or use `PYTHONPATH=src`. Start with the private
[prepared conversations](V2.md#reserve-a-private-test-before-adding-new-teaching-examples).
List the original JSON arrays in the same order used for preparation.
The project file selects the same held-out checks. Its contents stay local.

```sh
python tools/v2_sources.py data/private-prepared/naming.jsonl \
  --projects data/reserved-projects.json \
  --source examples/v2/naming.json --source data/naming-revised.json
```

Without a review, expect exit **3**, 30 pending and zero documented.
The report counts 15 generations, 15 revisions and 38 suggestions.
Seven original names were marked accurate and eight inaccurate. The
conversation digest is
`178d9182d685ce4169a900cee23e6c53f840cebec2b8823f332c1a106e66d3d6`.
The command rebuilds the messages using the normal checks, including
the full assistant ratings. It compares the ordered result with the
prepared file. Source hashes use the same canonical JSON as `v2.digest`.
Whitespace and object key order outside strings do not matter. Reordering
examples, changing a message or regrouping sources invalidates the old
review. Run the [wording screen](V2.md#check-project-wording-across-both-learning-tasks)
separately.

## Record a private review

Use one source file per group with the same origin and permission.
Store the review and original evidence privately under ignored `data/`.
Copy the reported `training_sha256` and each source digest into a JSON
file like this one.

```json
{
  "training_sha256": "<conversation digest>",
  "sources": {
    "<first source digest>": {"status": "pending"},
    "<second source digest>": {"status": "pending"}
  }
}
```

Use `excluded` for an ineligible source. After checking the actual
evidence for a group, a reviewer can instead record `documented` with
four additional fields.

| Field | Private content |
| --- | --- |
| `origin` | Authorship, assistance and relevant source revision |
| `reviewer` | Who reviewed the evidence |
| `private_training_basis` | Why the grant covers this use and any applicable limits |
| `evidence_sha256` | SHA-256 of the original permission record's bytes |

Append `--review data/review.json` and supply each referenced local file
via `--evidence PATH`. Multiple sources can reference one grant when it
covers all of them. Exit **1** means verification failed. Exit **3**
means a source is pending or excluded. Remove excluded sources and
prepare a fresh set before use. Exit **0** means every group has a
matching record and evidence file. The checker cannot interpret a grant,
authenticate a reviewer or authorize training. Ben retains that decision.
The audit prints only hashes, counts and review status. It leaves existing
preparation and testing commands available for development.

## Which revisions require a scientific judgment?

The source audit reports `revision_coverage` for the submitted names.
It counts originals marked accurate and inaccurate separately, using
the supplied `faithful` flag. Within each group the four counts add up
to the number of originals. Generation requests and replacement titles
are excluded.

| Count | What happened to the submitted name |
| --- | --- |
| `passed` | Spells the acronym and respects every wording constraint |
| `failed_spelling_only` | Violates spelling or the internal-letter limit |
| `failed_wording_only` | Omits a required phrase or uses an excluded term |
| `both_failed` | Fails both checks |

For example, the [public MOON exercise](../examples/v2/naming.json)
uses the right initials and includes “Orion Nebula.” The project maps
outflows, while the submitted name says orbits. It counts under
`marked_inaccurate.passed`. The PAIR original contains a banned term
and counts under `marked_inaccurate.failed_wording_only`.

When selecting examples, look for accurate and inaccurate originals
that both pass the rules. Otherwise a spelling failure or a banned
term might give away the intended judgment. These counts cannot
establish that the supplied labels are correct or that the examples
have permission for training. Permission checks and exit codes stay
the same.
