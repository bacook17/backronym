# Can the trained models do the V1 jobs?

An astronomer needs the name to spell the word **and** describe the project.
The strongest use of the trained astronomy model so far pairs it with a
Codex writer. The fully local writer often loses the science while fitting
the letters. Keep the offline tool experimental.

## What each stage did

1. **Specification.** Take a target, science brief or abstract and the
   maximum number of letters allowed inside words.
2. **Concept expansion.** Give only the science to a model. Save the
   resulting terms and phrases, keeping their order and repetitions.
3. **Generation.** Give a separate writer the entire vocabulary, original
   description, target and spelling rule. Ask for up to five names once.
4. **Validation.** Python checks letters in order and removes repeats.
   Extra words are allowed, even with initials only. Skipping a content word
   costs five alignment points. Connectors are free.
5. **Evaluation.** If there are eligible names, give a separate model the
   original description and numbered names. It sees no target, vocabulary
   or spelling score. A missing assessment can leave a project empty.
6. **Ranking.** Combine 40% spelling with 60% name quality for each
   qualifying name. Keep every request in the results, including failures.

The [selected V1 workflow](V1-CONCEPTS.md) met the practical tie criterion
on 360 development projects. Each V2 comparison below used that sequence.
Two independent Codex sessions per group read pooled, shuffled valid drafts
without origins, scores or display decisions. A project succeeded when both
readers would show a colleague the **same displayed name**. The before-review
count includes eligible drafts that never reached the user. It uses the
same votes. These AI judgments can share biases. They measure neither human
approval nor live OpenRouter performance.

## Direct substitution on 1,000 projects

The astronomy role supplies vocabulary and evaluates the names. Each list
went to both writers. We checked the actual inputs and replayed the replies
through [the same code](V2-CREATION.md#test-the-shared-workflow). Codex ran
in separate sessions by role. Each local role used its own fine-tuned
Qwen3-1.7B adapter on the same base.

| Astronomy | Writing | Any valid draft | Agreed before review | Agreed after review | First choice agreed | Agreed in ≤8 words |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Codex | Codex | 950 | 907 | 895 | 895 | 80 |
| Local | Codex | 944 | 893 | 819 | 811 | 82 |
| Codex | Local | 68 | 8 | 8 | 8 | 8 |
| Local | Local | 70 | 0 | 0 | 0 | 0 |

These are project counts. The 900 invented briefs and 100 credited astronomy
abstracts have distinct targets spanning 2–16 letters. Each allows zero,
one or two internal letters. The 360 previous V1 reference attempts received
fresh readings alongside 640 more. This is a stress test. Some target
words are deliberately implausible. The earlier
[1,000-project test](V2-WIDE.md) omitted the explicit vocabulary step and
used other settings. Its results stay separate.

**Five to eight letters.** Of 605 projects, the two workflows with Codex
writing succeeded on 540 and 500 respectively. Only 23 and 21 received an
agreed name of eight words or fewer. Across all target lengths, the median
shortest agreed name on a successful project had 13 words in both workflows.
All eight successes with local writing had three or four letters. Four
depended on using the target itself or its letters in isolation.

**What changed with local astronomy?** With Codex writing, local vocabulary
gained 37 and lost 51 projects before review. The paired difference was
−1.4 percentage points (95% interval −3.2 to +0.4). Local scientific review
then lost the last agreed draft on 74 projects, including 49 incomplete
assessments. The all-Codex review lost 12. End to end, substituting local
astronomy gained 40 and lost 116 projects (−7.6 points, −10.0 to −5.3).
These estimates resample paired projects within length and letter allowance.
The reviewers saw different drafts, so the difference includes variation in
writing.

**What happened to individual names?** The table counts drafts in parsed
replies. An unreadable batch contributes zero drafts and a failed project.

| Astronomy | Writing | Returned | Spelled correctly | Distinct valid | Displayed |
| --- | --- | ---: | ---: | ---: | ---: |
| Codex | Codex | 1,291 | 1,251 | 1,251 | 1,231 |
| Local | Codex | 1,317 | 1,271 | 1,271 | 1,137 |
| Codex | Local | 4,803 | 93 | 91 | 69 |
| Local | Local | 4,254 | 96 | 96 | 68 |

The fully local run lost one project during expansion and 56 due to failed
writing replies. On 873 more requests no draft passed spelling. On the
remaining 70, the readers never agreed on a valid draft even before review.
The tool displayed a suggestion on 51 projects. At least one reader flagged
a scientific problem on 22 of those.

## What if the writer tracks the spelling while drafting?

The writer learned to produce one plain name at a time. On a previously
selected set of 100 of the same projects, we restored its
[original writing method](V2-CREATION.md#try-the-spelling-guided-writer).
It tracks six partial spellings and returns up to three proposals. The
prompt, format, search and number of drafts change together. We retained
the full vocabulary and the same validation, evaluation and ranking.

| Workflow | Valid on 100 | Agreed on 100 | Valid on 61 with 5–8 letters | Agreed on those 61 |
| --- | ---: | ---: | ---: | ---: |
| Fully local, list format | 9 | 0 | 0 | 0 |
| Fully local, spelling guidance | 95 | 3 | 57 | 0 |
| Local list writer with Codex astronomy | 10 | 3 | 2 | 0 |
| Guided local writer with Codex astronomy | 96 | 9 | 59 | 3 |
| Codex writer with local astronomy | 93 | 81 | 55 | 48 |
| Codex throughout | 95 | 90 | 58 | 53 |

The guided writer recovered many correct spellings. Two fully local
successes used three letters and one used four. It displayed suggestions
on 72 projects. At least one reader flagged a scientific problem on 40 of
those. Among five-to-eight-letter targets, both
readers accepted a valid draft on three projects with Codex vocabulary and
zero with local vocabulary. No jointly accepted project was lost during
review in either guided run. Earlier saved drafts from this writer without
a vocabulary pass had four agreed projects out of 100 before review,
including one of the 61 five-to-eight-letter projects. This historical
comparison covers drafting only. All these counts use the fresh readings
for this 100-project comparison.

## Does the vocabulary itself stay on topic?

Some local lists introduced unrelated objects or techniques. In one
follow-up on those 100 projects, we changed only the vocabulary
instructions. Instead of aiming for 12–20 terms, we asked for about eight
phrases linking the scientific subject to actions and measurements. We
included two unrelated examples. The writer still received the entire list.

Two fresh AI readers per group compared lists to descriptions. They saw
neither target letters nor names. Both had to agree that the entire list
was useful without deleting a material scientific error. A list could
omit details. We counted invalid replies as failures.

| Source of terms | Agreed lists on 100 | Agreed lists on 61 with 5–8 letters | Median phrases in a valid reply |
| --- | ---: | ---: | ---: |
| Original local instructions | 12 | 7 | 23 |
| Focused local instructions | 55 | 36 | 10 |
| Codex | 100 | 61 | 14 |

The focused instructions gained 47 projects and lost four. The paired
difference was +43 percentage points (95% interval +32 to +54, resampling
whole projects). Shorter lists have fewer chances to introduce an error.
Readers may recognize a model's style or share its assumptions. A writer
can use parts of a flawed list and ignore an excellent one. This extra
check measures vocabulary quality on previously seen development cases.

## Did better lists yield better names?

We held the spelling guidance and the rest of the pipeline fixed. Two
fresh readers per group judged the new names alongside the earlier drafts.
The same names sometimes earned different judgments on this reading.
Compare the rows within this table.

| Workflow | Agreed on 100 | Agreed on 61 with 5–8 letters | First choice agreed on those 61 |
| --- | ---: | ---: | ---: |
| Fully local, original terms | 4 | 0 | 0 |
| Fully local, focused terms | 5 | 3 | 1 |
| Guided local writer with Codex astronomy | 12 | 4 | 4 |
| Codex throughout | 90 | 53 | 53 |

The focused lists gained four projects and lost three overall. All three
gains in the 5–8 group had five letters, allowed two internal letters and
used eight words or fewer. No project in that group lost its last agreed
name. The difference was +4.9 percentage points (95% interval 0 to +11.5,
resampling whole projects). Among the 36 focused lists the vocabulary
readers endorsed, the writer produced an agreed draft on just two. Even
with Codex lists it did so on only four of 61. Better terms alone rarely
solved the writing problem.

Two focused lists failed. The writer produced 285 correctly spelled drafts
across 95 projects. The tool displayed suggestions on 70. At least one
reader flagged a scientific problem on 32 of those. Of 23 incomplete
assessments, ten were interrupted by a runtime restart. We counted those
as failures without retrying. None of their drafts had both readers'
support before assessment, so restoring those assessments could not raise
the agreed count. Excluding those ten projects gives five successes out of
90 with focused terms and four with the original terms.

## Did practice with vocabulary help?

The original writer trained on long abstracts without term lists. A copy
of it practiced on shorter excerpts paired with the kind of vocabulary it
sees in the focused test. This gave little evidence of a gain in writing
quality. We stopped after the planned single training pass and comparison.

The training pool contained 123 short excerpts from previously credited
training sources. The astronomy model returned lists that passed format
and input checks for 112
(111 CC BY 4.0, one CC0). We kept all 286 associated pairs of acronyms
and names, drawn from 125 distinct training names. Of the 286, only six
used eight letters. These were automatically matched examples of uncertain
quality. Selecting excerpts that
shared words with an existing name made the task easier. No development
brief or reader judgment went into the fit. Seven acronym words also occur
among the 1,000 development targets. No draft from either writer appeared
in full in these 125 training names or 112 excerpts.

We continued the [writing adapter](V2-WRITER.md) for 112 CPU updates.
The rank-eight query and value adapters on the last four layers had
229,376 trainable parameters. We used a fresh AdamW optimizer, 12 warmup
steps, a peak learning rate of 0.00004 and cosine decay. Only the name
and stop token contributed to the loss. Both adapters loaded in a fresh
offline process. This experiment cannot separate the effects of shorter
briefs, vocabulary and repeat exposure to the same answers.

On the same 100 development projects, both spelling-guided writers
received the same 98 complete lists. Two failed expansions remained
failures. We kept the six search paths, limit of three drafts, spelling
rules, separate astronomy reviewer and ranking fixed. An identical review
request on the same project retained its original answer or failure.
Two new Codex readers per group judged shuffled valid drafts from both
writers, including rejected names. Each count below is a count of projects.

| Targets | Writer | Valid draft | Agreed before review | Agreed after review | Agreed first choice | Agreed in ≤8 words | Empty |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5–8 letters (61) | Previous | 56 | 10 | 6 | 3 | 5 | 17 |
| 5–8 letters (61) | Updated | 57 | 9 | 9 | 4 | 7 | 13 |
| 6–8 letters (37) | Previous | 34 | 3 | 2 | 1 | 1 | 10 |
| 6–8 letters (37) | Updated | 35 | 3 | 3 | 1 | 1 | 8 |
| All 100 | Previous | 95 | 18 | 11 | 7 | 10 | 30 |
| All 100 | Updated | 96 | 14 | 13 | 7 | 11 | 20 |

For five to eight letters, the update gained three projects and lost none
after review (+4.9 percentage points, 95% paired interval 0 to +11.5).
Only one gain remained when we excluded the same five projects with
interrupted reviews from both sides (six versus seven of 56). Both writers
scored zero on the 14 six-letter and nine eight-letter targets. All three
successes among longer targets in the table used seven letters. No agreed
result depended on repeating the acronym or spelling it with isolated letters.

Across all 100, four gains and two losses gave +2 points (−3 to +7).
Excluding the ten interrupted projects gave 11 of 90 on both sides.
Intervals resample whole paired projects. Of 285 and 288 valid drafts
respectively, 173 and 202 reached the display. Incomplete assessments
affected 23 and 14 projects. At least one reader flagged a scientific
problem in a displayed name on 32 and 36 projects respectively.

The same unchanged suggestions earned agreement on six of the 61
five-to-eight-letter projects in this reading and three previously.
That variation alone matches the apparent gain after training. The updated
writer also had **fewer** projects with an agreed draft before review.
Keep the fully local writer experimental. The combination to check for a
demo is the original local astronomy model with a connected Codex writer.

## Reproduction and limits

Use the [comparison helper](../tools/staged_models.py) and
[local settings](V2-CREATION.md#local-inference-settings). Use the
[astronomy adapter](V2-ASTRONOMY.md) continued on 10,237 excerpts and the
[writer](V2-WRITER.md) continued on 5,990 additional training pairs. Keep the
earlier 761-abstract model separate. Compare the two writers with identical
term lists. Keep the first answer to every distinct task, including failures.
The private experiment used batched CPU inference. The serial helper can
give different answers due to rounding. For an exact software check, compare
the bytes supplied to the model and replay the saved replies through
validation and ranking.

A clean installation of the Python package replayed all 4,000 direct
workflows from saved replies. It reproduced the successful results and
the stage where each failed attempt stopped. With a simulated OpenRouter
transport it also checked the 2,950 individual request previews for the
all-Codex reference. No provider received a brief during these checks.

The raw texts, model files, individual judgments and traces remain private.
The twelve final projects remain sealed. Only the targeted practice run
changed weights in these comparisons. There were no paid model calls.
