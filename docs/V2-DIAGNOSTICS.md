# Can the model spot a scientific error or write a title directly?

**14 December 2026.** Each of the [four local conditions](V2-NAMING.md)
approved all six submitted titles on a separate revision test. Three
were accurate and three contained scientific errors. None of the
adapters is ready to grade names for users.

## Scientific judgments

The revision test asks for both a verdict and suggestions. We reused
the six [revision controls](V2-BASELINE.md#can-an-assistant-recognize-an-already-accurate-name).
A verdict needs a readable batch, a Boolean decision about the submitted
title and a nonempty explanation. We counted that decision independently
of spelling or the ratings of suggested replacements. Every model got
the three accurate titles right and missed all three errors. An approval
rate alone would conceal that failure.

We then asked only about the scientific claim in each of
[twelve titles](V2-SCIENCE.md#a-fresh-test-with-two-titles-per-project).
These are six other projects with one accurate title and one inaccurate
title each. The model saw **one title at a time**, with its description.
It had to provide a reason and a verdict. A pair counts as correct only
if the model accepted the accurate title and flagged the inaccurate one.

| Condition | Accurate accepted | Inaccurate flagged | False alarms | Missed errors | No valid verdict | Pairs correct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unchanged | 4 | 0 | 1 | 5 | 2 | 0/6 |
| Astronomy | 6 | 1 | 0 | 4 | 1 | 1/6 |
| Titles | 5 | 0 | 0 | 4 | 3 | 0/6 |
| Astronomy then titles | 2 | 0 | 0 | 1 | 9 | 0/6 |

Every row accounts for 12 first attempts. A missing judgment counts
against the pair. It is recorded separately from an explicit wrong
answer. In the first three rows the missing verdicts lacked the required
fields. In the last row nine responses reached the limit of 896 tokens
without ending. In each of those nine responses, at least one ten-word sequence occurred 15 or more times.
Its single recorded miss therefore gives a misleading impression if
read without the missing verdicts. We did not assume that a correct
decision implied a good explanation.

These are BF16 tests with a schema in the system message, greedy decoding
and a fresh context for each case. Each model ran offline with the same
settings as in the [full naming test](V2-NAMING.md#how-we-compared-them).
The shorter science task changes the prompt and the requested answer.
Keep these counts separate from the older constrained GGUF results.
The development keys stayed out of the model inputs.

## Starting directly with a title

The training exercise supplied an empty question and the beginning of
the first suggestion. In the full naming test every local response
wrote a nonempty question before the first title. We tested a change
to the prompt on the original six public projects after observing this
difference. This exploratory check does not replace the original test.

We compare only the first draft in model order before ranking. For each
of two new attempts per project we supplied the exact response prefix
used in [title training](V2-TITLES.md), ending at the opening quote of
the title. In one condition we kept the full schema in the instructions.
In the other we used the shorter training prompt. No letters were forced.
Generation stopped when the first JSON string was complete, the model
ended the response or it hit the token limit.

| Condition | Full reply, first draft | Start at title, full instructions | Start at title, training instructions |
| --- | ---: | ---: | ---: |
| Unchanged | 2/6 | 2/6 | 0/6 |
| Astronomy | 2/6 | 2/6 | 0/6 |
| Titles | 1/6 | 0/6 | 0/6 |
| Astronomy then titles | 1/6 | 1/6 | 0/6 |

The table counts new titles that spell the acronym and obey phrase
rules. An unchanged original never counts as a new title. With the
training instructions, five drafts passed those rules across 24 attempts.
All five copied the submitted title. One title-trained attempt with
the full instructions reached the token limit before closing the title
string. It counted as a failed project.

Across the three columns there were four distinct eligible project
and title pairs. Two fresh AI editors independently declined all four
as written. Earlier decisions were available for three identical pairs
and led to the same conclusion. The title-only checks stop before the
assessment fields. They cannot measure whether the model would produce
a usable complete response.

## Decision

Keep the existing application unchanged. Neither additional astronomy
training nor more copies of the same title exercise are justified by
these results. A more useful next test is to make the local model
concentrate on a single title and give it explicit help with the
letter and phrase requirements. Keep spelling checks separate from
scientific review. Do not use the final projects for prompt iteration.

## How to check the counts

The original files are private. From the evaluation checkout, run
these commands with the same offline environment and
`PYTHONPATH=src:tools:data/pilot`. These checks read saved results
and verify the earlier reports without running the model again.

```sh
for stage in base direct-761 title-names-only title-combined
do
    python data/paired/score_science.py "$stage"
done
python data/paired/report_prefix.py --votes data/paired/prefix-votes.json
```

For the revision controls, match each original verdict to the Boolean
key for that project. For paired titles, use the correct title index
for each pair. Count an invalid or absent verdict as unassessed. For
the last table, use the first item of the original reviews array or the
first complete title string in each new recording. Apply the same
`mechanical_checks` as the [full comparison](V2-NAMING.md). Exclude
copies after normalizing whitespace and case. All six projects remain
in each denominator.
