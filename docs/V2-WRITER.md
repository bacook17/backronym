# Does training on more names help the offline writer?

**The result is mixed.** Two independent AI readers liked at least one
suggestion on **10 of 100 projects before further training and 13 after**.
Twelve projects gained a name the readers liked, nine lost one, one
succeeded both times and 78 missed both times. Four of the 13 successes
just spelled out the target letters in front of a description.

Keep the [Codex Skill](SKILL.md) as the first choice for naming.
The new writer is a private offline experiment. This comparison closes
the current training phase. It gives us little reason to replace the
earlier demo or to start another training run.

## Where the suggestions went

The first four rows count names. The remaining rows count projects out
of 100. A useful name means both readers accepted the same wording.
The archived demo used a different prompt and search method.

| First attempt | Before | After | Archived demo |
| --- | ---: | ---: | ---: |
| Finished names | 291 | 297 | 300 |
| Distinct names passing spelling | 291 | 297 | 300 |
| Names hidden by the astronomy reviewer | 195 | 193 | 145 |
| Names shown | 96 | 104 | 155 |
| Projects with a name shown | 47 | 51 | 61 |
| Useful draft before review | 11 | 13 | 13 |
| Useful name shown | **10** | **13** | **12** |
| Useful first choice | 6 | 10 | 12 |
| Useful name of eight words or fewer | 4 | 8 | 9 |
| Useful name using every content word's initial and no internal letters | 0 | 1 | 0 |

The new writer completed a spelling on 99 projects. Review left 49
projects empty, including the one with no drafts. On 37 other projects
neither reader liked any displayed name. On one more, only one reader
liked a suggestion. The reviewer hid one draft that both readers liked,
but the same project kept another useful name.
Even showing every draft would have left 87 projects without a name
both readers liked. There were no failed requests. The short-name check
counts the parts of hyphenated words separately.

### How length mattered

Each cell counts projects with a useful name on display.

| Letters requested | Projects | Before | After | Archived demo |
| --- | ---: | ---: | ---: | ---: |
| 2–4 | 30 | 6 | 5 | 5 |
| 5–6 | 38 | 4 | 6 | 6 |
| 7–8 | 23 | 0 | 1 | 1 |
| 9–16 | 9 | 0 | 1 | 0 |

Only 493 of 5,990 new training pairs had more than six letters. Just one
had nine or more. The test asked for more than six letters on 32 of 100
projects. The small groups and differences in subject and letter choice
make it hard to isolate the effect of length.

### What the readers missed

The spelling check can accept the whole acronym as one word or a series
of single letters. Both readers sometimes accepted a description with
that label attached. After seeing the results, we counted again ignoring
names containing the target as a whole word or as consecutive one-letter
words, splitting on anything outside A–Z and ignoring case. This left
**3 projects before, 9 after and 12 in the archived demo**. Only one of
the 32 longer targets survived for the new writer. This extra check can
also flag legitimate words. It did not change any scores or rankings.

The original readers of the [larger benchmark](V2-WIDE.md) counted
four successes for the archived demo on these same 100 projects. The
fresh readers counted 12 on the identical suggestions. That shift
exceeds the difference between the two writers. Compare the writers
within this set of readings and treat small differences cautiously.

## What changed

We kept the [creation workflow](V2-CREATION.md#how-the-models-work-together)
fixed and changed only the writer's training. The starting writer had
learned from 709 acronym and name pairs, drawn from 228 names for 60
projects. The continuation adds **5,990 pairs from 2,016 distinct names
for 538 new projects**. One name can supply several acronyms.

### How the original ACRONYM tool supplied examples

1. We reserved a separate set of 2,092 papers from the
   [astronomy collection](V2-COLLECTION.md) and used the first 600 in a
   fixed hash order. A local Qwen3-4B-Instruct-2507
   model read the full abstract without the paper title or a requested
   acronym. We asked for three to five words on alternating papers and
   six to eight on the others. One interrupted attempt counted as a
   failure. Of 600 papers, 538 contributed at least one name.
2. We screened the suggestions for length, repetition and copying.
   Cook's [ACRONYM](https://github.com/bacook17/acronym) found 3,986
   pairings with words in the SCOWL dictionary. Taking initials added
   2,004 pairings. We verified the spellings, allowing unused words and
   up to two internal letters. In all, the pairs cover 4,456 distinct
   acronym strings. On 486 of 538 projects, no single proposed name
   could satisfy every spelling request for that project.
3. We reversed the task. The smaller writer received the abstract,
   acronym and internal-letter limit and learned to predict the name and
   the end of the answer. No reader decisions or benchmark answers went
   into the fit. The [input builder](V2.md#reproduce-a-project-name-training-example)
   reproduced all 51,824 supervised tokens.

We kept the credits and transformation records for every paper.
The 538 contributing sources include 523 under CC BY 4.0 and 15 under
CC0. Their authors did not supply or endorse the generated names.
We checked the 108 names retained for training from the first 32 papers.
Two Codex readers agreed 63 were usable, disagreed on seven and rejected
38. Nine of the 38 changed the science according to both readers. The
writer learned from all 108 regardless of the votes.

## Comparing the writers

Before running either writer, we chose 100 projects across 18 subjects
from the [1,000-project benchmark](V2-WIDE.md). We excluded the 48
used to try the new search. Selection used the project and acronym
metadata alone. The sample includes 90 fictional projects and 10 real
abstracts. We allowed zero, one or two internal letters on 33, 34 and
33 projects respectively.

None of the 100 descriptions occurred in either writer training set. Nine
acronym strings occurred in training on other projects. We kept the
twelve final cases sealed.

Both writers use the same [subword search](V2-CREATION.md#writing-with-subwords),
six paths, target-aware prompt, spelling limit and original
[761-paper astronomy reviewer](V2-ASTRONOMY.md). Each gets one batch
of up to three names, with no hints, retries or repairs. The archived
demo uses the original word list and gives the writer a different
prompt. Only the two new runs isolate the effect of further training.

We pooled each project's distinct spelling-valid drafts, including any
hidden by review. Each half of the sample went to a separate pair of
Codex readers, with a different shuffle for each reader. In total,
877 distinct drafts received 1,754 votes. The readers saw no origin,
rank, scores or prior decisions. We counted a project as a success
only when both readers liked the same displayed suggestion as written.
Empty attempts and errors stayed in the denominator.

These are AI judgments on familiar development cases. They cannot
predict how often astronomers will like the suggestions. A miss does
not establish that the requested letters were impossible to fit.

## Did any draft repeat a training name?

We checked the 297 saved drafts from the larger writer, including the 193
hidden by the astronomy reviewer. **No complete draft appeared as a run
of words in any source checked.** This includes drafts shorter than the
eight-word window used to check project descriptions.

| Text checked separately | Records | Longest shared run | Drafts with that length | Of those, shown |
| --- | ---: | ---: | ---: | ---: |
| Writer training names, one per project and name | 2,244 | 3 words | 18 | 11 |
| Writer training briefs, as supplied | 598 | 4 words | 11 | 8 |
| Astronomy reviewer training abstracts | 761 | 5 words | 5 | 3 |
| Paper titles for all credited sources | 1,359 | 5 words | 3 | 1 |

These rows can overlap. The titles serve as a separate reference. Using
the full source abstracts for the 53 shortened writer briefs left the
longest match at four words. The reviewer first sees names after drafting.
Shared wording with its sources cannot establish that the writer learned
those words from them. Scientific terminology can recur independently.
This check cannot rule out paraphrases, memorization or overlap with
other pretraining material. It gives no permission to redistribute files.

To reproduce the check with your own records, install the package and
start Python in the checkout's `tools/` directory. Pass plain names
without spelling marks. Give the [checker](../tools/v2_overlap.py) one
source per string and run it separately for each set of sources. For
the last column, repeat with just the displayed drafts and use the same
word length as in the full batch.

```python
from v2_overlap import draft_overlap

drafts = ["Measuring Asteroid Periods", "Measuring Asteroid Spin"]
papers = ["We are measuring asteroid periods.", "Spin changes with time."]
print(draft_overlap(drafts, papers))
# {'drafts': 2, 'sources': 2, 'contained': 1, 'longest_words': {'3': 1, '2': 1}}
```

The checker normalizes Unicode with NFKC, folds case and treats spaces,
punctuation and underscores as word breaks. It counts each draft once
at its longest match within any single source, including zero words for
no match. `contained` counts drafts found in full, even inside longer
sources. A repeated draft across requests counts each time. Keep the
inputs private and verify their provenance and completeness separately.
The checker returns counts only and leaves the suggestions unchanged.

## Reproducibility

We installed the private Linux application and Python package in clean
directories on Linux x86-64 with CPython 3.12 and pip 26.2.2. With
network connections blocked, both returned identical names and scores
on two installation checks. One exercised the application's HTTP
handler in memory. We separately replayed both replies in Chromium
over loopback at three screen widths. These checks are outside the
100-project comparison. We have not tested other platforms.

The private CPU run continued the Qwen3-1.7B writer for one pass,
tuning 229,376 rank-eight LoRA parameters on the query and value
projections of the final four layers. It used AdamW, a peak learning
rate of 0.00008, 32 warmup steps and at most eight examples per update.
The 989 updates took about four hours and 40 minutes on two CPU threads,
excluding example preparation and evaluation. Additional charges were
$0. We kept the [astronomy model](V2-ASTRONOMY.md) separate from these
writing weights. The source texts, credits, generated names, votes and
adapters remain private. The following SHA-256 values identify the records.

| Record | SHA-256 |
| --- | --- |
| Source and label manifest | `eb84af4b251814a4c6c7f33386da976beef42921de8103db73f405fd2b808b08` |
| Writer training plan | `c4a9ffa26985e037229fe9ff50766357efe1bb82cf21a54b33196fc4416cc8aa` |
| Completed training record | `ecd76ff8c16c4415206253bd6c0fdabb9248ba566f04201a40e1ee4d11f96c1d` |
| Writer adapter used for inference | `7cce55119bd72e0abc616aa303493422109be1f17ada376388b4ffcbce0065c7` |
| Test selection | `5104e9cf3df148480efcd6d1668ad9082b7c5a8989da132ffddc121ff13ef25e` |
| Paired comparison | `5dacb2101e648f7bf9d32b686e9c21b1fdb55e9a37c2bac53ea0420d5a0f49f5` |
