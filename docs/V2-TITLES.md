# Can we teach spelling from actual astronomy titles?

An author can supply a title without telling us how they would rate it.
We can use the title itself as a narrow exercise in spelling a given
acronym. A model trained this way would still need separate tests for
scientific judgment, scoring, and the full response format.

**14 December 2026.** We prepared and checked 250 private examples.
No teaching targets came from
the [30 example conversations](V2-SOURCES.md), model responses or
editor votes.

## Where the examples came from

Start with the [46,588 direct training records](V2-COLLECTION.md).
The abstract supplies the project description and the exact paper title
is the proposed expansion. Derive a target from the title. These matches
do not imply that the authors used or endorsed the acronym.

We tried two ways of finding targets. Keep the source text, credits,
licenses and dictionary notices together in private storage.

- **Dictionary words.** Search for short English words that spell
  using the title in order. Every content word must contribute. Allow
  up to two internal letters, all within the first four letters of a word.
  We used the local Debian hunspell-en-us dictionary (SCOWL), omitting
  affix expansions. We matched 331 unique titles to distinct words.
  After screening against other examples and evaluation cases, 325
  remained for review.
- **Initials.** Require every content initial, allowing connectors to
  contribute or be skipped. Keep five to eight letters and screen out
  uncommon letter combinations. This produced 469 additional pairs
  with separate source papers and targets.

We set aside 30 shuffled cases from each pool. Two independent AI
editors considered 28 of 30 titles in each sample scientifically
supported. When also judging the appeal of the acronym, both kept
12 of 30 dictionary pairs and 5 of 30 initials pairs. Long strings
of initials were often hard to pronounce. The samples differ in
length and selection. These counts describe the sources and do not
measure model performance.

## What goes into the trial

We excluded cases overlapping the 761-paper astronomy run and required
every content word of the title to appear in the abstract. This left
318 pairs, of which 283 fit the 1,024-token limit for creation. We kept
250 distinct papers and targets. For 125 we asked for a new name.
For the other 125 we removed one word to create an original that fails
the requested spelling rule. The expected repair is the source title.
These artificial errors exercise missing words. They cannot measure
whether a model can spot a wrong scientific claim in a well-spelled name.

| Check on the selected examples | Count |
| --- | ---: |
| Initials only / one / two internal letters allowed | 139 / 42 / 69 |
| Examples with a locked term | 110 |
| Paper labels CC BY 4.0 / CC0 1.0 | 248 / 2 |
| Total input tokens / supervised title tokens | 224,979 / 2,353 |

Two AI editors also inspected the first 40 cases after shuffling
this selection. Here the acronym was given. Both judged 38 titles
scientifically supported and 35 both clear and supported. Both found
the 19 repairs useful. A source match alone does not
establish suitability for a project brief.

## Selection for the private trial

We set aside all 40 inspected examples, including the disagreements.
These form an exploratory sample separate from the 12 final projects.
One AI editor checked each of the remaining 210 titles against its
abstract. We excluded two overstatements and eight ambiguous titles.
For example, a title could suggest a detection when the underlying
project only forecasts detectability.

The resulting **200 training examples** include 99 creations, 101
missing-word repairs and 89 cases with a locked term. We kept 108
initials-only cases, 36 allowing one internal letter and 56 allowing
two. The 198 CC BY and two CC0 records account for 179,814 input
tokens. Only 1,882 title tokens contribute to the training objective.
All labels reproduce source wording. No editor reasoning or decision
is an answer for the model to learn.

## Recheck title labels

Use the same [pinned tokenizer](V2-PREFLIGHT.md#check-a-tokenizer-without-loading-weights)
as the astronomy pilot. From a checkout with `src` and `tools` on the
Python path, use this synthetic example to exercise the encoder.

```python
from v2_titles import encode_titles

cases = [{
    "project": {
        "target": "MAP",
        "description": "We measure pressure across different regions of an atmosphere.",
        "max_internal": 0,
        "original": "Mapping Pressure",
    },
    "title": "Mapping Atmospheric Pressure",
}]
examples = encode_titles(cases, [], tokenizer, max_length=1024)
```

Supply actual protected projects in place of the empty list for any
real check. Validate the source terms, paired credit and text hashes,
project separation and [wording overlap](V2.md#check-project-wording-across-both-learning-tasks)
before encoding. The helper checks spelling, phrase rules, exact
normalized collisions and the title token boundary. It does not
authorize training or replace those source checks.

The encoder uses the V1 prompt with thinking disabled and supplies
the beginning of the first JSON suggestion as context. Only tokens in
the title receive labels. Stop immediately after the last title token.
This avoids inventing scores, explanations or a stopping rule. Keep
these partial examples separate from complete assistant conversations.
We reproduced all 250 token and label digests against the private
trial index. Recheck the full generation and revision workflow on
independent briefs before claiming any benefit.
