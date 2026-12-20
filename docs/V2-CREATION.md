# Create a name with a local astronomy model

An astronomer wants **TIDES** for a study of infrared dust emission in nearby young
supernovae. One possible name is **T**racking **I**nfrared **D**ust **E**mission from
**S**upernovae. The tool should show a shortlist of names with the contributing
letters highlighted and one score per name. A good demo can have fewer than
five answers. If none qualify, it says so.

## How the models work together

The [latest model comparison](V2-STAGES.md) uses the same [six stages](V1-CONCEPTS.md) in every version. The older V2 creator commands below remain available for comparison. Those commands have a different prompt and can omit concept expansion. Their results describe only that setup.

| Stage | Current comparison |
| --- | --- |
| Specification | Read the acronym, brief or abstract and maximum number of internal letters. |
| Concept expansion | Suggest scientific terms and synonyms from the brief. |
| Generation | Supply the entire vocabulary list alongside the original brief, acronym and spelling budget. Request up to five names in one attempt. |
| Validation | Check exact spelling and remove duplicates in Python. Stop if no draft qualifies. |
| Evaluation | Assess only the eligible names against the original brief for scientific fit, clarity and flair. |
| Ranking | Combine spelling (40%) with name quality (60%). |

Use a frontier model for all three model calls as the reference. Substitute the local astronomy model for vocabulary and assessment, the trained writer for generation, then both. Count failures and empty lists. The [Skill](SKILL.md) follows the same sequence in its host session. Keep phrase constraints, revision, retries and vocabulary reuse outside this comparison.

Extra words are allowed in ordinary creation even at zero internal letters. Each skipped content word adds five alignment points. For example, **T**racking **I**nfrared **D**ust **E**mission from Nearby Young **S**upernovae spells TIDES using initials. Skipping “Nearby” and “Young” gives it 71/100 for spelling and at most 88/100 overall. Connectors are free. Existing-name review and phrase constraints keep their earlier rules. See [scoring](SCORING.md).

## Test the shared workflow

The [experiment helper](../tools/staged_models.py) runs the V1 tasks with
the chosen models. To try a single request privately from this checkout,
install the local dependencies below and supply three trusted GGUF files.
The weights remain private. The helper loads one model at a time on CPU.
No account, network access or additional generation attempt is involved.

```python
from pathlib import Path
from backronym import Request
from tools.staged_models import offline

folder = Path("/path/to/private-models")
project = Request("TIDES", "Measure infrared emission from dust in nearby supernovae.")
try:
    result = offline(project, base=folder / "base.gguf",
                     astronomy=folder / "astro.gguf", writer=folder / "generator.gguf")
except ValueError as error:
    print("Attempt failed.", error)
else:
    print(result["counts"])
    for item in result["suggestions"]:
        print(item["marked"], item["score"])
```

This is an experiment. A reply can reach the output limit, including on
the short example above. In that case `offline` raises a `ValueError`.
Keep the failed attempt in the results. A completed attempt can also
return an empty list of suggestions.

The writer in this test gets the full vocabulary and the exact V1 writing
instructions. The JSON grammar controls the reply structure. It cannot
make a name spell the requested word. The model learned a different
format, one plain title, and usually runs with a search that keeps track
of the letters. A poor score here describes this particular substitution.

The separate spelling-guided experiment uses the original single-title
prompt and a search that tracks six partial spellings. It returns up to
three drafts. Changing the prompt, output format, draft count and search
together means we cannot attribute a difference to any one change.

### Try the spelling-guided writer

In the example above, supply one additional argument to `offline` for
this separate experiment. Use the pinned Qwen3 tokenizer listed
[with the local model files](#run-entirely-offline).

```python
try:
    result = offline(project, base=folder / "base.gguf",
                     astronomy=folder / "astro.gguf", writer=folder / "generator.gguf",
                     writer_tokenizer=folder / "writer-tokenizer.json")
except ValueError as error:
    print("Attempt failed.", error)
else:
    print(result["counts"], result["suggestions"])
```

This selects the writing method before any model runs. It still calls
the astronomy model for terms, passes the entire list to the writer,
checks the drafts, and sends eligible names to the same V1 assessment
and ranking stages. There is no second attempt if writing fails.

### Compare models on one project

For matched comparisons, call `compare(project, frontier=reference,
astronomy=astro, writer=naming)`. Each argument after the project is a
function that takes one [task](V1-CONCEPTS.md#run-the-stages-in-python)
and returns a decoded reply. Supply saved replies or independent offline
sessions. The helper makes up to ten calls per project and provides no
payment or consent flow. To compare the guided writer in both local
writing conditions, pass the following callback as `writer`.

```python
from tools.staged_models import guided_writer

naming = guided_writer(base=folder / "base.gguf", adapter=folder / "generator.gguf",
                       tokenizer=folder / "writer-tokenizer.json")
```

| Result key | Vocabulary and assessment | Writing |
| --- | --- | --- |
| `frontier` | Reference | Reference |
| `astronomy` | Astronomy adapter | Reference |
| `naming` | Reference | Naming adapter |
| `offline` | Astronomy adapter | Naming adapter |

Each vocabulary response goes to both writers on the same project.
Assessment sees only the original brief and eligible names. The helper
returns `result`, `replies` and `failed` for each row. Return `None` for
a recorded failure. A reply rejected by V1's `advance` stops that path
and preserves the earlier validated replies. V1 can also discard a
single unusable grade, for example a precision above four. In that case
the stage finishes and the corresponding name stays out of the results.
Exceptions in a callback cancel the
comparison. Preserve raw failures privately in the callbacks. Count a
finished result with no suggestions as an empty attempt. Keep every
requested project in the denominator.

### Compare two versions of the writer

To test a training change, keep the astronomy model and its instructions
fixed. Use the same spelling search and tokenizer for both writers.

```python
from functools import partial
from tools.staged_models import compare_writers, guided_writer, local_reply

astro = partial(local_reply, base=folder / "base.gguf", adapter=folder / "astro.gguf")

def writer_for(file):
    return guided_writer(base=folder / "base.gguf", adapter=folder / file,
                         tokenizer=folder / "writer-tokenizer.json")

rows = compare_writers(project, astronomy=astro,
                       previous=writer_for("generator.gguf"),
                       updated=writer_for("updated.gguf"))
```

This example uses the default V1 vocabulary instructions. For a comparison
with [focused terms](V2-STAGES.md#did-better-lists-yield-better-names),
use an astronomy callback that applies the focused instructions at expansion
only. One expansion feeds both writers the same complete
list. A failed expansion counts against both. Only identical assessment
requests on this project share their first response, even if it failed.
Changing the order of names changes the request. There are at most five
calls and no reuse across projects. Inspect `rows["previous"]` and
`rows["updated"]` for the validated replies, result and failed stage.
For a replay, match the original project, model and full task in each
callback. Preserve the first failure as `None` and raise an exception
if the task differs or the record is missing.

### Local inference settings

The local models use Qwen3 with thinking disabled and a context of
4,096 tokens. The JSON calls use temperature 0.4, top-p 0.94 and seed
42. Expansion, list writing and assessment reserve 320, 512 and 768
output tokens respectively. The [guided writer](../src/backronym/_subword.py)
instead uses model scores and spelling progress to select token sequences.
A truncated JSON answer ends the attempt. The serial example and batched comparison can have
different numerical rounding. For exact checks of the software, replay
the saved replies and compare every task, eligible title and final score.

## Run entirely offline

The remaining sections describe the older creator and its comparison
tools. For exact historical scores and shortlist order, use
[the earlier V2 revision](https://github.com/bacook17/backronym/tree/83fd826deb5a177cc855d40823b4ea02de1950c9).
It charged 30 points for skipping a content word. Replaying identical
drafts with the new five-point cost can change their ranking.

The experimental Python command can run from a local bundle. Use a trusted
copy of all four files in one folder. The astronomy and generation adapters
must match the same Qwen3 base and chat template. Model files and the word
inventory are separate from the software. There is no public model download
yet.

| File | Purpose |
| --- | --- |
| `base.gguf` | Base Qwen3 language model |
| `astro.gguf` | Astronomy adapter for optional vocabulary and evaluation |
| `generator.gguf` | Independently trained adapter for drafting names |
| `vocabulary.npz` or `writer-tokenizer.json` | The vocabulary for the chosen writing experiment |

Use exactly one vocabulary in each folder. Original bundles keep
`vocabulary.npz`. For the [subword experiment](#writing-with-subwords),
use the [Qwen3-1.7B tokenizer](https://huggingface.co/Qwen/Qwen3-1.7B/resolve/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/tokenizer.json)
saved as `writer-tokenizer.json`. This selects a different generation
method and gives the model the letters in its instructions. It requires
the same three model files with a compatible writing adapter. The
tokenizer alone cannot write names.

For a computer that stays offline, follow the [Linux CPU
guide](V2-OFFLINE.md). It includes a check you can run before transferring
the model. For a connected setup, run the commands below from the checkout.

Install the experimental `local-v2` extra and give the command the folder path.
It pins llama-cpp-python 0.3.38 because the decoder uses its native batch and
context APIs. An ordinary V1 installation stays unchanged. Install dependencies
and obtain the trusted files before disconnecting. Creation itself needs no
credentials. Missing files and inference errors never trigger a remote request.

```sh
python -m pip install '.[local-v2]'
python -m backronym.creator MAP 'We measure asteroid rotation periods.' \
  --local /path/to/bundle --max-internal 0
```

Starting with `0.1.0.dev2`, use `.[local-v2]` in place of `.[v2]`. The old
extra name could make pip 25.0.1 fail with `Invalid version: 'local'` even
on a basic installation. The separate `.[local]` extra is unchanged.

For an unpublished project, use `-` to read the brief from standard input.
This keeps it out of command arguments and shell history.

```sh
python -m backronym.creator MAP - --local /path/to/bundle < brief.txt
```

## How offline writing works

With the original vocabulary, the local writer reads the science brief.
The search receives the acronym and the spelling budget. It tracks up
to six possible beginnings of
a name in parallel, using the writer's probability of each next token. It
checks how much of the acronym a word could spell before choosing which
paths to keep. A low-probability word stays costly even if it is the only
word that fits. The same model can finish a noun phrase after spelling the
last letter.

The search uses the project's own words, familiar terms for naming projects
and related words from a local astronomy vocabulary. It explores the first
five letters of a word and at most two internal letters in total, even when
the supplied limit is higher. It can skip one to three content words,
depending on the acronym length. The shared validator independently finds
the best alignment using the user's actual budget.

A batch returns up to three completed names for validation. The number of
drafts counts these names, excluding partial paths explored inside the search.
All three drafts can spell the acronym and still be scientifically wrong.
Expect fewer options for difficult targets and occasional near-duplicates.

The vocabulary file stores plain NumPy arrays. Each lower-case ASCII entry
in `words` has one row in the word-topic matrix `factors` and one positive
number in each of `idf`, `norms` and `counts`. Project words contribute
inverse-document-frequency-weighted vectors. Their sum scores related
words by dot product divided by the corresponding entry in `norms`. Counts
supply a frequency ordering when the brief has no recognized word.
No source abstracts are needed for inference.

### Writing with subwords

The experimental writer can build words from smaller pieces of text in
the model's own vocabulary. At each step, it considers likely continuations
and some that start with the next desired letter. It keeps up to six paths,
favoring progress through the acronym while penalizing repeated words and
skipped content words. It scores completed names by how likely the model
considered the whole phrase, including the decision to stop.

This search uses a restricted set of ASCII characters and up to two
internal letters, subject to the requested limit. It can leave extra words
out of the acronym. After generation the same spelling check, astronomy
review and ranking apply. A search with no completed spelling returns an
empty batch. There is no retry or network fallback.

In this bundle the model reads the project, target and spelling limit
together. The [48-project comparison](V2-WIDE.md#letting-the-writer-build-new-words)
tested just the search change, using the original prompt in both cases.
That comparison does not measure the effect of adding the letters to the
prompt or continuing training.

The [100-project follow-up](V2-WRITER.md) kept both the prompt and
search fixed. Continuing training on 5,990 additional examples changed
the count of projects with a name both readers liked from 10 to 13.
On four of the 13 the writer repeated the letters in front of a
description. Inspect whether a result actually expands the acronym.

## How local review works

The astronomy model sees the original brief and one quoted name at a time.
It compares the likelihood of “Yes” and “No” to a question about scientific
fit. If “No” is at least as likely, the name drops out. For a positive
answer, the difference in support supplies a rough precision score. The model's
expectation of the closing quotation mark estimates whether the wording
sounds complete. A final choice in the same sequence supplies a flair score.
The three estimates feed the same ranking formula as the assistant checks.

A high score can still reward awkward wording or an invented observation.
Use the output as a shortlist and check the science.

## Try the hybrid command

Use Python 3.10 or newer and a local Qwen3 base GGUF with its matching
astronomy LoRA GGUF. Both files must already exist. This repository
provides the code only. The model uses local CPU inference.

```sh
python -m pip install '.[local-v2]'
python -m backronym.creator MAP 'We measure asteroid rotation periods.' \
  --model /path/to/qwen3.gguf --astro /path/to/astronomy.gguf \
  --frontier openai/gpt-5.4-mini --max-internal 0
```

For this mode, set `OPENROUTER_API_KEY` privately in the environment.
Check the exact outbound request in an interactive terminal. Type `SEND` to approve that request once.
OpenRouter and the selected provider receive the brief, acronym, spelling
setting and any vocabulary hints. An approved call can incur charges.
Never send unpublished material without permission. The local reviewer
uses the original brief and valid names. Model scores are estimates and
can miss scientific mistakes.

Use `--max-internal any` for an unrestricted number of internal letters.
Add `--concepts` for optional vocabulary. Use `--json` to see the counts
for drafts returned, spelling passes, distinct valid names, ranked names
and names shown. A batch with three drafts, two duplicate valid names and
one miss has three returned, two passed and one distinct. Only that single
distinct name is evaluated.

## Verify the workflow without a key or weights

```sh
python -m unittest discover -s tests -p 'test_staged*.py'
python -m unittest discover -s tests -p 'test*creation.py'
```

To test the search and the optional native bindings with fake inputs, run
these additional checks from the checkout.

```sh
python -m unittest discover -s tests -p 'test_subword.py'
python -m unittest discover -s tests -p 'test_guided.py'
python -m unittest discover -s tests -p 'test_v2_branches.py'
```

The tests supply fake responses to exercise the real request preview,
approval, letter checks and ranking. They do not measure model quality.
Compare generated drafts and useful final names separately on the same
briefs when testing new models. Record attempts even when no name survives.

## How to compare first batches

This historical comparison uses a three-proposal limit and omits the
vocabulary pass. Its results apply only to the earlier workflow.

For the larger baseline see [1,000 projects and 100 paired comparisons](V2-WIDE.md).
It also tests two reviewers on identical drafts. The smaller trial below
used independent drafting sessions, so it answers a different question.

The private demo used eight development projects to choose a writer.
We fixed the writer, spelling search and review settings before opening
six new fictional briefs. These six are now evaluation examples. They are
separate from the twelve reserved final cases.

1. Give every version the same acronym, brief and spelling limit. Keep
   optional vocabulary off. Save the first batch, including empty results.
2. For V1, use the assistant to draft and rate names. For V2a, give a
   separate assistant the generation instructions and run the local
   astronomy reviewer on its valid suggestions. We used Codex for these
   independent batches. This comparison did not test a live OpenRouter
   model or isolate the effect of changing reviewers.
3. For V2b, run the local writer with and without its writing adapter.
   Keep the base model, vocabulary file, search and astronomy reviewer
   fixed. This isolates the effect of the writing adapter in that setup.
4. Report how many finished drafts spell the target and how many names
   reach the shortlist. Shuffle all distinct valid names for each project
   and hide their scores, sources and ranks from two readers.
5. Count a project as covered if the readers agree on a displayed name
   they would show an astronomer as written. Separately count projects
   where both readers accept the first suggestion. Divide each count by
   the total number of projects. An empty list fails both checks.

The readers were separate Codex sessions. Their judgments give a quick
development check. Astronomers may disagree. Keep the briefs, responses
and decisions out of training. Keep model files, input data, credentials
and private runs out of Git.

### Compare the two adapters on the same drafts

The [offline comparison helper](../tools/compare_adapters.py) separates a
change in the names written from a change in which names survive review.
For each project the base writer and the trained writer each draft once.
Both reviewers see each writer's distinct spelling matches in the same order.

| Entry | Writer weights | Reviewer weights |
| --- | --- | --- |
| `unchanged` | Base | Base |
| `astronomy_only` | Base | Astronomy |
| `naming_only` | Writing | Base |
| `combined` | Writing | Astronomy |

All four use the same base model, prompt, subword search, spelling limit
and ranking rules. The unchanged condition still has the spelling search.
Vocabulary expansion stays off. This tests the current two-adapter design.
The [earlier four-way trial](V2-NAMING.md) used paper titles and a different
training sequence.

With a trusted [subword bundle](#run-entirely-offline) and the local runtime,
the following call runs inference on one development project. It makes no
network requests. Save the result privately before collecting votes.

```python
from pathlib import Path
from backronym import Request
from tools.compare_adapters import collect

request = Request("MAP", "Measure asteroid rotation periods.", max_internal=0)
systems = collect(request, Path("/path/to/bundle"))
```

Use this mapping for `systems` below. To compare with an assistant, first
[match its saved batch](#match-a-saved-assistant-batch) to the same project.
The helper never calls the assistant. Give both readers the union
of distinct valid names without revealing sources, ranks or model grades.

[Count each batch once](#count-a-shared-batch-once) when reporting
generation totals. A failed writer leaves two failed entries. A failed
review retains that writer's drafts and affects only that entry. Empty
batches and spelling misses need no review. The helper never retries.
Its [tests](../tests/test_compare_adapters.py) use simulated models and
establish no new quality result.

### Resume an interrupted comparison

For a comparison that may span several sessions, use `record` in place
of `collect` from the start. Choose one private output path for the
entire run. Use a clean source checkout, a fixed installation and a
trusted local bundle. The following example runs local inference on
one fictional project. It makes no hosted requests.

```python
from pathlib import Path
from subprocess import check_output
from backronym import Request
from tools.compare_adapters import record

projects = {"example": Request("MAP", "Measure asteroid rotation periods.", max_internal=0)}
revision = check_output(["git", "rev-parse", "HEAD"], text=True).strip()
saved = record(projects, Path("/path/to/bundle"), Path("/private/run/first.json"),
               revision=revision, resume=False)
rows = saved["rows"]
```

Give each project a unique ID. The output directory must already exist,
be private and support SQLite locks and hard links. Keep both the JSON
and its `.progress` file out of Git. They can contain unpublished text.
Once the original process has stopped, resume an unfinished recording
with the same inputs and path and `resume=True`. A fresh path would
start a new trial. A completed JSON file cannot be overwritten.

The recorder checks the ordered IDs and normalized prompts, file contents
of all four bundle inputs, search settings, runtime versions and supplied
revision. Keep the software and files unchanged throughout. The revision
label comes from the caller. It cannot detect local edits.

Before each model call the recorder saves its place. If the call loses
its result, it stays failed as `Interrupted`. For example, losing the
astronomy review after the first writer finishes preserves that writer's
drafts and any completed review. Only untouched calls run on resume.
`failures` and `seconds` use the project position, starting at one, and
the writer (`base`, `trained`) or review entry from the table above.
Interrupted calls and skipped reviews have no elapsed time.
Use the resulting `rows` for either of the next two steps.

### Match a saved assistant batch

For a comparison, ask the assistant for **up to three** proposals on its
first attempt, even though the staged Skill accepts five. Count all
drafts, including spelling misses and duplicates. No trimming, retries
or substitutions. Save the request and the raw proposals before checking
the names. Keep the ID and brief in a private record outside the Skill
checker. Save the assistant's actual inputs independently of the local run.

This fictional example uses the one project in `rows` from `record` above.

```python
from tools.reference_batches import with_assistant

attempts = [dict(id="example", target="MAP", description="Measure asteroid rotation periods.",
                 max_internal=0, proposals=[
                     dict(phrase="Measuring Asteroid Periods", precision=4, clarity=4, flair=2)
                 ])]
rows = with_assistant(rows, attempts)
```

Use `proposals=[]` for a completed empty response. In place of `proposals`,
use `failed=True` for a failed call and include `drafts` if only evaluation
failed. Keep the original responses and failure records privately. The
[helper](../tools/reference_batches.py) checks that IDs match one to one,
compares the normalized acronym, brief and spelling limit, and enforces
the same three-draft cap on every system. It checks the assistant grades
and shortlist against the Skill code. It makes no model calls and cannot
establish whether someone retried a request.

The [original 1,000-project comparison](V2-WIDE.md) already used this
three-draft limit. Matching the saved proposals again reproduced the
same grades, shortlist order and reader counts. This includes 43 empty
assistant replies and one interrupted local attempt.

### Prepare two blind reviews

Two readers can see the same names in different orders. Match their
decisions by project and wording. A repeated acronym can belong to two
different projects. A draft may appear in several systems or disappear
from every shortlist during review.

The [offline helper](../tools/blind_batches.py) makes two independent
shuffles. Give it one private row per project with the original brief
and the saved `systems` above. Use a unique ID even for repeated targets.
Keep every attempt, including failures. Run the following Python from
the trusted source checkout with BACKRONYM installed. The comparison
tools live in that checkout. Keep all private files outside Git. If using
`collect` alone, first build `rows` from its `systems` as follows. Skip
this block if you already have rows from `record` or `with_assistant`.

```python
rows = [dict(id="example", target=request.target, description=request.description,
             max_internal=request.max_internal, systems=systems)]
```

Now prepare the two forms.

```python
import secrets
from tools.blind_batches import forms, restore
from tools.first_batches import report

seed = secrets.token_bytes(32)
first, second = forms(rows, seed=seed)
```

Save the seed with the original rows. Keep them separate from the readers.
Give each reader only their own JSON text and the
[verdict definitions](#check-the-science-of-saved-names). Each form
contains a separate code per project, the target, the brief and a
`verdicts` object. Replace each blank string with one letter. Leave an
empty object alone. Do not share private projects with an outside service.

Each distinct spelling match appears once per project, including names
hidden by review, a failed assessment or the display limit. When only
case differs, the helper chooses one observed spelling consistently across
systems. Sources, scores, ranks and original IDs stay off the forms.
The wording itself may still suggest its source.

After both readers finish, use the two completed JSON strings in the
original reader order. The result fits the [shared writer
report](#count-a-shared-batch-once).

```python
assessed = restore(rows, completed_first, completed_second, seed=seed)
writers = {
    "unchanged": "base", "astronomy_only": "base",
    "naming_only": "trained", "combined": "trained",
}
if "assistant" in rows[0]["systems"]:
    writers["assistant"] = "assistant"
counts = report(assessed, writers=writers)
```

Readers can reorder the projects or names within either form. Missing
votes, duplicate JSON keys, the wrong form and changed names or briefs
stop the join.
The codes bind the reader slot, request ID, normalized request and name
set. Keep the original drafts, grades and run records for provenance.
The helper cannot establish who filled out a form.

Replaying existing decisions through the helper reproduced the
[1,000-project counts](V2-WIDE.md) and the separate
[100-project writer comparison](V2-WRITER.md). In the latter, the three
writers had 888 spelling matches across 877 distinct project and name
pairs. Nine names occurred in two systems and one in all three. Each
reader judged each wording once per project. No new names or judgments
were needed for this check.

### Count saved first batches offline

From a checkout with the package installed, run
`python -m tools.first_batches < batches.json` or import `report(rows)`
from `tools.first_batches`. Supply a UTF-8 JSON array without briefs.

```json
[{
  "id": "x", "target": "MAP", "max_internal": 0,
  "systems": {
    "one": {
      "drafts": ["Measuring Asteroid Periods"],
      "grades": [{"precision": 4, "clarity": 4, "flair": 2}]
    },
    "two": {"drafts": [], "grades": []}
  },
  "votes": {"Measuring Asteroid Periods": [true, true]}
}]
```

Use a unique string ID per request, even for repeated targets. Include
the same systems on every row. Use `{"failed": true}` if generation failed.
If only review failed, include the original `drafts` alongside `failed`.
These still count toward generation and yield zero displayed names.
Otherwise supply one grade per distinct valid name in draft order. Give each valid
name exactly two reader decisions, sharing them across systems and ignoring
case. Include names dropped by review or outside the top five. Use boolean
`votes` as above, or the [detailed verdicts](#check-the-science-of-saved-names)
below, consistently across all requests.

The report contains only labels and aggregate counts. Both readers
must accept the same name for it to count toward `useful_valid` before
review or `useful_shown` after ranking. Divide `has_useful_valid`, `covered`
and `first_kept` by all `requests` for the share with a useful draft, a
useful displayed name and a useful first choice. For each pair of systems,
the report separates requests where just one succeeds, both succeed or
neither succeeds. Empty batches and failed attempts stay in the denominator.

Three extra counts describe how the [accepted names fit](V2-WIDE.md#how-much-did-the-names-have-to-stretch).
Each counts requests with at least one displayed name that both readers
liked and that satisfies the stated condition.

- `covered_initials` uses only initials, including every content word.
  Connectors like *of* can be skipped.
- `covered_short` uses up to eight words. A hyphen starts a new word.
- `covered_short_initials` meets both conditions in the same name.

These describe the saved shortlist. They have no effect on the spelling
budget, ranking or suggestions shown to a user.

### Count a shared batch once

If two reviewers see the same three drafts, generation produced three
names. Each reviewer made three decisions. To keep those counts separate,
pass the Python report a writer label for every system. Use the same
label only for systems that reuse one attempt per request. For the
[four local conditions](#compare-the-two-adapters-on-the-same-drafts),
use the saved rows and this mapping.

```python
from tools.first_batches import report

counts = report(rows, writers={
    "unchanged": "base",
    "astronomy_only": "base",
    "naming_only": "trained",
    "combined": "trained",
})
```

Give a separately generated assistant batch its own label. Independent
writers count separately even if they suggest identical wording. The
report checks that shared copies agree on the raw drafts and their order,
including spelling misses, duplicates and failed attempts. Check the
brief and settings against the original run records separately.

- **Generation and validation** · In each `writers` entry, `failed` and
  `empty` count requests. The `returned` drafts split into
  `validation_rejected` (unusable text or failed spelling), `duplicates`
  and `distinct` valid names.
- **Evaluation and ranking** · For each entry in `systems`, the `distinct`
  names split into `unrated` (review failed), `review_rejected` (zero
  precision), `below_limit` (ranked outside the shortlist) and `shown`.
  `review_failed` counts affected requests. A failed review can leave
  several names unrated.

The original `report(rows)` and command-line output stay unchanged.

### Check the science of saved names

An awkward expansion and a fluent name for the wrong measurement can both
get two negative votes. To keep the reasons, replace `votes` with `verdicts`
on **every** request. Supply a two-letter string for each distinct valid name,
one letter per reader in the same order across systems. For example, if both
readers would keep the example above, use
`"verdicts": {"Measuring Asteroid Periods": "YY"}`. Use an empty object
when no system produced a valid name.

| Letter | Reader's judgment |
| --- | --- |
| Y | Worth showing an astronomer as written |
| M | Changes a central object, measurement, method or claim, or invents science |
| N | Broken or forced wording |
| V | Too vague to identify the project |

Only `YY` counts as useful. Only `MM` flags a scientific problem. Two readers
flagging different names on the same project do not establish agreement.
These judgments can miss real mistakes. The original boolean format still
produces its original report, with no assumptions about why readers voted no.

- `science_flags_valid` counts distinct spelling matches flagged by both
  readers before review. `science_flags_shown` counts flagged names in the
  displayed shortlist. Compare these with `distinct` and `shown`, respectively.
- `has_science_flag_valid` and `has_science_flag_shown` count affected
  **requests** at each stage. `first_science_flag` counts requests whose
  first suggestion was flagged. Empty and failed requests stay in the total.
- `echoes_shown` counts displayed names that contain the target as a whole
  word or consecutive one-letter words. `covered_without_echo` counts requests
  with a displayed `YY` name left after setting those copies aside. This
  [diagnostic](V2-WRITER.md#what-the-readers-missed) splits on anything
  outside A–Z and a–z and ignores case. It can flag ordinary words like “map”.
  It never promotes a sixth name or changes the original shortlist.
