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

The private project suite fingerprint is
`8da606d2b710e8d7c19e98429fe489dfaafa9b386fc4ed7f33398d1d10689d13`.
To replay the saved responses in the original private workspace, run

```sh
python tools/v2.py compare data/control-assistant.json --projects data/controls.json \
  --votes data/control-judged.json --verdicts data/control-key.json
```

These results describe one assistant simulation. No remote provider was
called, and no local result is implied for this new set.
