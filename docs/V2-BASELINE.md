# How many names would we keep?

On 13 December 2026 we tried six fictional [development projects](../examples/v2/projects.json)
with two sources of suggestions. A fresh Codex assistant produced a usable
name on all six. The existing small local model produced none that both
reviewers would keep. This diagnostic sets a starting point for V2.

| First attempt | Local Qwen3 1.7B, Q4_K_M | Codex assistant simulation |
| --- | ---: | ---: |
| Completed responses | 6/6 | 6/6 |
| Responses with no drafts | 2/6 | 0/6 |
| Drafts returned | 20 | 8 |
| Failed spelling or required/excluded wording | 18/20 | 0/8 |
| Distinct mechanical passes | 2 | 8 |
| Shown after review and removal of the original | 1 | 8 |
| Titles kept by both independent editors | 0/1 | 6/8 |
| Projects with a usable first choice | 0/6 | 6/6 |
| Incorrect original expansions flagged | 0/3 | 3/3 |

Two independent AI editors received the same alphabetized pool of displayed
names per brief. Scores, ranks and model labels were hidden. Both had to
choose *keep*. One suggested editing a second SNOW suggestion to specify
water ice. Both suggested editing a lengthy FLUX alternative to clarify the
measurement. The assistant's first choices all survived. This small exercise
cannot estimate live user success or substitute for astronomers' judgment.

## Where the local model failed

TIDE and SNOW returned empty lists. SPIN, VEIL and DUST each had five
drafts with no mechanical passes. Only FLUX had any matches. One repeated
the submitted original. The one new option still claimed the project measured
luminosities when the brief specified flare durations. Both editors rejected
it. Every original in this development suite was scientifically wrong.
Researcher-supplied names that are already accurate need separate testing
to measure unnecessary corrections.

These failures suggest starting with **how to construct and revise names**.
Test short examples with exact initials, a locked phrase, and a scientific
quantity that must survive paraphrasing. Include examples where the submitted
name is already correct. Compare this with the separate astronomy-language
experiment. More vocabulary alone may leave the spelling failures untouched.

## Reproduction and limits

The local run used the [previously verified file](TRIALS.md#conditions-and-limits)
with SHA-256 `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`.
Each project had one CPU attempt with llama-cpp-python 0.3.38, four inference
threads, a 4,096-token context, structured JSON decoding, temperature 0.4,
seed 42 and an 896-token response cap. The six requests took 1,945 seconds
in total on a shared two-CPU host while other tests ran. This is too slow
for an interactive demonstration here. Measure again on an idle reference
computer. No training, model download or OpenRouter payment was involved.

The assistant was given the same messages and response schemas in a fresh
session and asked for first attempts without feedback. It did not run under
the local decoding constraints. This is a simulation with different runtime
conditions. Neither a live provider comparison nor the final unseen test
has been completed.

The local job started before the [evaluation code](V2.md) began hashing
the output schema and display limit as well as the prompts. The new checker
correctly rejected the earlier fingerprint. We retained both originals,
replayed the local responses with the original scorer and verified identical
message text, schema including field order and display limit for each case.
The earlier suite identifier starts with `d8fb42f5`. The expanded identifier
starts with `e5c34ac1`. Never replace a mismatching digest in an old run.
Use the current recorder for new comparisons.

For a new run under the expanded fingerprint, use revision `45c3baf`, the
specified checkpoint and the [local recording commands](V2.md#compare-first-attempts).
Preserve first replies privately. The exact assistant samples are not
reproducible from temperature or seed. Repeat the blind review with new
judges and report the counts separately.

## Can an assistant recognize an already accurate name?

A separate development check used six new fictional **revision** projects.
Every submitted title satisfied spelling and phrase rules. The author of
the cases and a second AI editor independently agreed on all six scientific
verdicts before scoring. Three names were accurate and three changed the
science. These cases are distinct from the 12 reserved final projects
and the 30 teaching fixtures.

A fresh Codex assistant simulation accepted all three accurate names and
flagged all three errors on its first replies. All eight proposed revisions
passed the mechanical checks. Two other blind AI editors agreed on keeping
seven, including the top suggestion on five of six projects. Both requested
an edit to a title about asteroid rotation because it obscured the survey's
measurement of spin periods. A correct verdict on the original does not
guarantee an improved name.

We then gave the unchanged local model the same six projects. **It
accepted every submitted title**, including all three scientific errors.
It attempted revisions on every project. Of 28 drafts, eight started
with the wrong letter and 17 exceeded the spelling budget. Seventeen
also missed a required phrase. All three mechanical passes copied the
submitted title, twice on one project and once on another. No new option
reached the editors.

| First attempts on the revision controls | Local Qwen3 1.7B, Q4_K_M | Codex assistant simulation |
| --- | ---: | ---: |
| Accurate originals accepted | 3/3 | 3/3 |
| Inaccurate originals flagged | 0/3 | 3/3 |
| Drafts passing spelling and phrase checks | 3/28 | 8/8 |
| Passing drafts that copied the original | 3 | 0 |
| Distinct new passing titles | 0 | 8 |
| Projects with a usable first choice | 0/6 | 5/6 |

The local model scored like an unconditional “accept” rule on this
sample. Passing the spelling check alone would overstate its usefulness.
Test both correct and incorrect originals even if the next model generates
many more options.

The private project suite fingerprint is
`8da606d2b710e8d7c19e98429fe489dfaafa9b386fc4ed7f33398d1d10689d13`.
The recorder and installed application came from `cdab1b5`. The local run
used the same checkpoint, runtime and settings as the public baseline.
Its six replies used 4,143 prompt tokens and 2,468 completion tokens. Another
offline evaluation shared the CPU for part of this run. The assistant
comparison remains a simulation. No provider was called.

To replay the saved responses in the original private workspace, run

```sh
python tools/v2.py compare data/wheel-v2/local-controls.json data/control-assistant.json \
  --projects data/controls.json --verdicts data/control-key.json \
  --votes data/wheel-v2/pooled-votes.json
```

All eight displayed titles and briefs matched the earlier blind ballot
exactly, so we reused both original votes. The same comparison script
returned byte-identical scores with the installed wheel, the V2 checkout
and the application source from V1 at `b256946`. This checks scoring on
the saved replies. The shared installation test does not establish how
an adapted model would perform.

[Asking about the science alone](V2-SCIENCE.md) caught all three
errors on these controls. On six fresh pairs of titles the same model
accepted both the accurate and inaccurate versions every time.

## Do four worked examples help?

On 13 December 2026 we repeated the public six-project comparison on the
same local GGUF, once with four worked examples and once without. **Neither
condition produced a usable name.** With examples, the model flagged
two of three inaccurate originals. One explanation for DUST falsely said
the proposed name contained “planet.” The word appeared in the exclusion
list. Count a correct verdict separately from a sound explanation.
All three originals contained errors, so this trial cannot measure false
alarms on accurate names.

| First attempts | Plain | Four examples |
| --- | ---: | ---: |
| Completed replies | 6 | 6 |
| Empty lists | 2 | 0 |
| Drafts returned | 20 | 6 |
| Started with the wrong letter | 17 | 6 |
| Right first letter but remaining letters impossible in order | 1 | 0 |
| Missed a required phrase | 14 | 4 |
| Failed at least one mechanical check | 18/20 | 6/6 |
| Displayed after checking and removing the original | 1 | 0 |
| Projects with a usable first choice | 0/6 | 0/6 |
| Incorrect originals flagged | 0/3 | 2/3 |
| Total prompt tokens | 4,043 | 6,899 |
| Total completion tokens | 2,019 | 475 |

A missing phrase can coincide with a spelling error. In either run,
loosening the internal-letter limit alone would have rescued zero drafts.
All six projects received a draft with examples, but **every draft started
with the wrong letter**. We then tested the [optional initials rule](V2.md#can-the-local-decoder-help-spell-the-acronym)
to see whether keeping the letters in order leaves room for good science.

The plain replies exactly reproduced the earlier six decoded replies. We
reused the two prior blind rejections after verifying the sole displayed
title and project matched exactly. There were no new titles to judge.
One seed on a small development set cannot establish a causal effect on
quality. The system instructions describe the final target before the
examples with other targets. A small model may find that confusing.

### Replay and checks

Use the [worked-example commands](V2.md#try-four-worked-examples-with-unchanged-weights)
with recorder revision `52ddfba` and the same GGUF, schema, temperature,
seed, context and output cap as above. We ran the examples condition first.
Replaying using `29d9b51` also reports reasons for discarded drafts.

```sh
python tools/v2.py compare data/demos/plain.json data/demos/examples.json \
  --compare-prompts --verdicts data/demos/key.json --votes data/demos/votes.json
```

Plain and example suite hashes begin with `e5c34ac1` and `bd60a209`.
An offline check using the GGUF vocabulary and a mock completion call
reconstructed all 12 rendered conversations. Every system instruction,
example and final user message arrived in order. The longest prompt was
1,180 tokens, leaving room for the full 896-token reply in a 4,096-token
context. This checks formatting, not whether the model followed the text.

The comparison produced byte-identical scores with the source checkout
and with a clean offline install of the Python wheel built at `cdab1b5`.
The package source did not change between these revisions. Both runs
used the comparison scripts from the checkout. The offline install
tested replay. It did not install a new inference runtime or test trained
weights.

## Can the model write a usable title if we enforce the initials?

**One project got a usable name.** On 13 December 2026 both blind
editors kept the first SPIN result, “Search for pulsars in nebulae.”
The project searches for pulsars and makes no claim to
measure their rotation. The name leaves out the restriction to nearby
nebulae. Two longer alternatives joined several words together and both
editors marked them for editing.

We repeated the same public prompts with a [rule for the initials](V2.md#can-the-local-decoder-help-spell-the-acronym)
applied while writing each title. The local model still chose the words.
The normal spelling, required phrase and exclusion checks ran afterward.

| First attempts | Plain | Initials required |
| --- | ---: | ---: |
| Completed replies / empty lists | 6 / 2 | 6 / 2 |
| Drafts returned | 20 | 20 |
| Spelled the target within its letter budget | 2 | 20 |
| Passed spelling and wording | 2 | 11 |
| Discarded by hard checks | 90% | 45% |
| Distinct passing titles after removing the original | 1 | 5 |
| Projects with at least one displayed title | 1/6 | 3/6 |
| Projects with a usable first choice | 0/6 | 1/6 |
| Inaccurate originals flagged | 0/3 | 0/3 |

All 20 new drafts matched the initials rule. Nine missed a required
phrase, including one that also used a banned term. Of the 11 passes,
five were repeats and one was a copy of the original. TIDE and SNOW
still had no drafts. Both editors rejected the displayed VEIL and FLUX
revisions. VEIL still confused expansion with evaporation. FLUX still
claimed a luminosity measurement where the project reported durations.

This one small test supports separating spelling from scientific
judgment. The initials rule leaves out valid internal-letter spellings,
and meeting it did little for the revision task. Keep this as an
experimental comparison. Do not substitute it for the user's spelling
settings or the application's checks.

### Reproduce the initials comparison

Record with `431eb59` and the [same GGUF and settings](#reproduction-and-limits).
Use the plain control from the worked-example comparison. We checked
that both sets of messages, checkpoint, runtime, seed, temperature and
output cap matched. Both used 4,043 prompt tokens. The initials replies
used 2,071 completion tokens. The initials suite digest begins with
`7347ba94`. Use the scoring script at `92ebbd3` or later.

```sh
python tools/v2.py compare data/demos/plain.json data/initials/trial.json \
  --compare-initials --verdicts data/demos/key.json --votes data/initials/votes.json
```

Two independent AI editors judged all six pooled titles with scores,
ranks and source labels hidden. Both decisions on the one repeated
plain title matched the previous blind review. We retained those earlier
votes. Scoring agreed byte for byte across the source checkout, the
installed wheel and the V1 application code. There was no training,
live provider call or use of the 12 reserved projects.

## Does matching the proposed training prompt change the result?

The [template check](V2-PREFLIGHT.md#match-the-actual-local-prompt-to-the-training-format)
found four missing tokens before each answer. On 13 December 2026 we
tested the corrected setting on the same six public projects. With ordinary
decoding, 24 of 26 drafts failed the hard rules. One pass copied the
original and the other still referred to luminosities instead of durations.
Both blind AI editors rejected it. Prompt compatibility matters for future
comparisons, but correcting it alone yielded no usable names here.

Requiring the initials again produced **one usable first choice out of
six**, this time DUST, “Detecting Unresolved Stellar Transits.” The model
had also accepted the erroneous satellite version submitted for revision.
A good suggestion can coexist with a bad assessment of the original.
The previous SPIN success did not carry over to this prompt.

| Matched input, unchanged model | Plain | Initials required |
| --- | ---: | ---: |
| Drafts returned across six projects | 26 | 30 |
| Spelled the target within budget | 2 | 30 |
| Passed spelling and wording | 2 | 25 |
| Distinct passes including the original | 2 | 9 |
| Distinct new passes | 1 | 7 |
| Displayed titles | 1 | 4 |
| Projects with a usable first choice | 0/6 | 1/6 |
| Incorrect originals flagged | 0/3 | 0/3 |

The initials run had 16 repeated drafts among its 25 passes. Two of the
nine distinct passes copied submitted names. Of the five hard failures,
two missed required words and three contained an excluded term. Both
editors rejected the displayed SPIN suggestion as well as the two FLUX
revisions, which still claimed luminosities.

### What would the initials rule exclude?

We separately applied `re.fullmatch(title_pattern(project), title)` from
`tools/v2_initials.py` to previously eligible suggestions. The rule allowed
only five of eight titles from the earlier Codex simulation, excluding
both SNOW options, including its usable first choice. Across 38 titles in
30 prepared naming fixtures, it allowed 30 of 31 titles with a strict
budget and just two of seven with a flexible budget. These are compatibility
counts on existing examples. They cannot predict the quality of newly
generated text. Keep flexible spelling available.

### Replay the matched runs

Use recorder `72a9ac4`, the same local GGUF and pinned tokenizer.
Record once with `--match-tokenizer data/preflight-tokenizer` and once
with that option plus `--initials`. Replay both together at `93c5c34`.

```sh
python tools/v2.py compare data/parity/base.json data/parity/initials.json \
  --compare-initials --verdicts data/demos/key.json --votes data/parity/paired-votes.json
```

Both recordings had the same verified prompt token digest beginning
`77300244`, with 4,067 prompt tokens each. Plain and initials replies
used 2,143 and 2,244 tokens respectively. All six grammar hashes matched
the earlier initials trial. Two fresh blind AI editors agreed on all five
displayed titles across both runs, including the two already judged for
identical briefs. We kept the original votes on those two. The installed
wheel, V1 application code and V2 checkout gave identical replay reports.
No private final prompt or training run was involved.
