# Can the model name a project from one sentence?

**14 December 2026.** The unchanged local model passed the rules on all
12 drafts with spelling enforced and on all 12 with vocabulary limits
added. Two independent AI editors found none they would both use as
written. A search for shorter teaching examples exposed another
problem. Most of the paper titles in a small sample made claims the
extracted sentence couldn't support.

## What the training examples leave out

Compare the [200 teaching examples](V2-TITLES.md) with the first
ranked suggestion for each public project in the
[assistant simulation](V2-NAMING.md). The latter is a reference for
the sort of language the task can involve. Other good solutions may
exist for the same projects.

| Feature | Teaching examples | Six public projects |
| --- | ---: | ---: |
| Words in description, median (range) | 173 (59–296) | 15.5 (14–21) |
| Every content word in the title appears in the description | 200/200 | 1/6 |
| Same check allowing words from the original and required phrases | 200/200 | 2/6 |
| Required phrase of two or more words | 0/200 | 3/6 |
| Excluded words | 0/200 | 3/6 |

Count words with `v2_overlap.words`, ignoring the checker's connectors
for title coverage. Inflected forms count as different words. For each
title compare sets of words irrespective of order. The 200 titles
were selected for that overlap. None occurs as a complete sequence in
its abstract. All 101 revision exercises omit one word while preserving
the first word of the answer. They never ask the model to correct an
unsupported claim in a name that already spells the target.

## Can spelling constraints close the gap?

We asked for a single title with a short instruction, then repeated
with a visible outline of the initials and required phrase. Each prompt
was used once per project per method. All six briefs, original names
where applicable, and user constraints stayed in place. We used the
unchanged BF16 checkpoint, greedy decoding, an opening quote and an
896-token limit. The two prompts requested initials even where a user
allowed additional flexibility.

| How a title was generated | Short prompt, new passes | With outline, new passes | Usable among passes |
| --- | ---: | ---: | ---: |
| Plain generation | 0/6 | 1/6 | 0/1 |
| Enforce initials and required phrases while writing | 6/6 | 6/6 | 0/12 |
| Also restrict the vocabulary | 6/6 | 6/6 | 0/12 |

The last two methods allow only next tokens consistent with a narrow
initials pattern, fixed phrase positions and limited connectors and
hyphens. The application then checks spelling, required phrases and
exclusions. An unchanged original earns no new pass. Two AI editors
assessed eligible drafts without method labels. Both had to keep a
title as written. Reuse votes only on identical titles for the same
project. Each row covers the same six projects twice.

With initials enforced, 11 of 12 drafts had at least one word exactly
at our 24-letter limit. Both editors flagged scientific errors in
7 of 12 drafts. We then allowed only words from the description or
required phrases, standard connectors, single uppercase initials, and
5,273 words that occur in at least two of the 761 training abstracts.
Count unique lowercase ASCII words of 2–24 letters once per abstract.
The longest output word fell to 12 letters. Both editors flagged
scientific errors in 10 of 12 drafts. These small exploratory checks
do not establish that the vocabulary rule worsens scientific accuracy.
Neither method met our threshold of two usable titles on different
projects with the same prompt. We stopped before trying the adapters.

## Can we get better briefs from the existing collection?

We tested one inexpensive source of new examples. Keep each title
unchanged and take one sentence from its own abstract. Use the two
[pinned source pools](V2-TITLES.md#where-the-examples-came-from)
in the private preparation workspace. Exclude the 60 earlier source
review cases, all 250 title exercises and the five remaining pilot
matches. This leaves 479 of 794 pairs.

Split on sentence punctuation followed by whitespace and a capital.
Avoid obvious dependent openings and abbreviation boundaries. Require
10–40 words, at least two distinct content words shared with the title
and at least one title term missing. Prefer more shared terms, then
shorter, then earlier. Keep the same project separation, source IDs,
text and credit hashes, dictionary notices and license filters.
These heuristics can still split a sentence incorrectly.

In source order, 402 titles had a candidate excerpt. Of these, 264
could lock a two-word phrase found in both texts. Sample 30 pairs
using Python 3.12 and `random.Random(9142026).sample(pairs, 30)`.
Two independent AI editors saw only the excerpts and titles. Both
found 24 briefs self-contained and 25 titles well worded, but only
11 titles fully supported by the brief. The same 11 passed all three
criteria, below our advance threshold of 24. No extracted pair was
used for training.

## Decision

Keep the current adapters private. Stop tuning on these six projects.
For a future trial prioritize short, independently authored examples
with [documented permission](V2-SOURCES.md). Include complete answers,
accurate originals to preserve and plausible scientific errors to fix.
Keep the existing validation step and the separate scientific review
in evaluation. The user still gets one clear shortlist. No new training,
product change or spending follows from this audit.
