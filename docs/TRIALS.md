# First model comparison

**Keep the offline generator as the default.** In one pass on five fictional astronomy briefs, the frontier agent gave 44 distinct expansions that passed the mechanical checks. The compact local model gave one. A fresh sixth request also exposed a weakness in the revised offline generator. None of these checks measures whether an astronomer would choose a name.

The table captures [commit 72e5ec9](https://github.com/bacook17/backronym/tree/72e5ec9). Replaying the files with a later version can change the offline results. See the follow-up below.

## What came back

Each entry is **distinct eligible names / drafts received** before the five-name display limit. Eligibility requires the target letters, spelling budget, required phrases and exclusions. Duplicates count once in the numerator. The [five briefs](../examples/briefs.json) were visible during development. The offline rules were revised using their failures. The [sixth brief](../examples/baseline/extra.json) was separate from that work.

| Target | Revised offline rules | GPT-6.3 Astra | Qwen3-1.7B Q4_K_M | Qwen elapsed |
| --- | ---: | ---: | ---: | ---: |
| FRIDAY | 16 / 36 | 10 / 10 | 0 / 2 | 26.73 s |
| LENS | 1 / 12 | 8 / 8 | 0 / 5 | 19.26 s |
| DUST | 1 / 5 | 6 / 6 | 0 / 10 | 21.93 s |
| ORBIT | 4 / 4 | 10 / 10 | 0 / 10 | 19.31 s |
| PULSE | 8 / 8 | 10 / 10 | 1 / 8 | 39.16 s |
| MIST (extra) | 0 / 0 | 8 / 8 | 0 / 2 | 35.95 s |

The [first prototype](https://github.com/bacook17/backronym/tree/6915fb3) returned shortlists for three of the original five. It showed 5, 0, 0, 5 and 5 names respectively. The revised rules show 5, 1, 1, 4 and 5. They now recognize deblending as an action and can connect a field to its measured quantity. They also avoid promoting a method from a sentence like “It does not use Bayesian inference.” More complex negation and comparison language can still mislead them.

## Read the names

- **FRIDAY** gave the same strong first choice from the rules and the frontier agent, “Fitting Radio Interferometric Data with Autodiff in Python.” The Y comes from Python. Qwen returned the required phrase twice with spaces removed.
- **LENS** shows the gap between validity and usefulness. “Learning Ellipticities from Noisy Shapes” conveys the estimation task. “Learning to Estimate Noisy Shapes” changes what is being inferred. Both came from the frontier agent and passed. The rule-based “Lensing Ellipticities with Noisy Shapes” leaves the action unclear.
- **DUST** yielded “Deblending Using Spectral Templates” from both the rules and the frontier agent. Qwen repeated “dust” ten times.
- **ORBIT** gave “Optical Recovery of Binary Inclinations Through Eclipse Fitting” from the frontier agent. It describes the direction of inference better than the offline “Optical Light Curves with Binary Inclinations.”
- **PULSE** allowed unlimited internal letters. Qwen's sole distinct match, “Pulse Timing Residuals,” omits the combination of observations from several sites.
- **MIST** asks for maps of silicate grain temperatures. “Mapping Interstellar Silicate Temperatures” is a straightforward solution. The rules failed to combine the relevant terms. Qwen repeated “Mist.”

A separate diagnostic constrained Qwen's generation to the missing initials, optional connectors and the exact two-word suffix on MIST, LENS and DUST. Even “Disposed of Uneven Spectral Templates” passed the DUST spelling check. These exploratory outputs are excluded from the table. A spelling grammar alone cannot establish scientific relevance.

## Replay without downloading a model

From the repository root after installing the package, run

```sh
python tools/compare.py --answers examples/baseline/astra --answers-model gpt-6.3-astra > frontier.json
python tools/compare.py --answers examples/baseline/qwen --answers-model Qwen3-1.7B-Q4_K_M > local-replay.json
python tools/compare.py --briefs examples/baseline/extra.json --answers examples/baseline/astra --answers-model gpt-6.3-astra > extra.json
```

Repeat the last command with the Qwen directory and label to check MIST locally. The reports recompute the current heuristic, ordering, selected letters and eligibility. Use `raw_count`, `eligible_count` and `verified_count` for drafts, distinct matches and shortlist size. Manual replay timings measure only reading and checking the saved replies. See [BASELINE.md](BASELINE.md) for fresh runs.

## Conditions and limits

- Both used the prompt text from [models.py at 6915fb3](https://github.com/bacook17/backronym/blob/6915fb3/src/backronym/models.py). The frontier run used a separate GPT-6.3 Astra agent at high reasoning effort for all five prompts in one context, with a fresh agent for MIST. Agents were instructed to save their first answers without using the verifier. Sampling parameters were unavailable. These are [agent responses](../examples/baseline/astra), not API benchmarks.
- The [local replies](../examples/baseline/qwen) used [Unsloth's Qwen3-1.7B-Q4_K_M.gguf](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/blob/d7f544eead698dbd1f15126ef60b45a1e1933222/Qwen3-1.7B-Q4_K_M.gguf), 1,107,409,472 bytes, SHA-256 `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`. The CPU binding was `llama-cpp-python==0.3.38`, with the model's chat template, JSON schema, temperature 0.4, a 4,096-token context and 896 output tokens maximum. No seed was specified. Weights are separate from the repository.
- Timings are single observations on a shared Linux machine with a two-CPU quota, four inference threads and an 8 GiB memory limit. The first five used one process with cached weights. Peak process RSS reached 2,379,032 KiB (2.27 GiB). FRIDAY and the independent MIST run include model loading. The two processes overlapped during PULSE and MIST. Times include validation and recording replies. Laptop performance remains unknown.
- There was no fine-tuning. The models had different runtimes and output controls. These six cases are for debugging and cannot establish model superiority across astronomy.

## Follow-up on names that end in a required phrase

With “Silicate Temperatures” kept, ST accounts for the end of MIST. The updated app recognizes that making maps is the action and interstellar dust clouds are the subject. It can suggest **Mapping Interstellar Silicate Temperatures** and **Maps of Interstellar Silicate Temperatures**. Choose **Dust temperatures** in the web app to try it.

We also wrote [six more projects](../examples/strict.json) with feasible names. The previous version found CIDER and CORE. The first change that fixed MIST still missed the other four. After reading those failures, we taught it to recognize solar layers and to connect a map of a distribution with the observed material. It gained MINE (“Mapping Interstellar Neon Emission”) and ECHO (“Estimating Coronal Heating of Outflows”). These are development examples. They were used to improve the rules.

Two examples still return no strict match. TRACE needs the program to move “afterglow” before “color evolution.” BOLD requires connecting an optical observation with line diagnostics later in the sentence. Its brief explicitly excludes Bayesian modeling. A plausible name is “Binning Optical Line Diagnostics.”

```sh
python tools/compare.py --briefs examples/strict.json > strict.json
```

The next question is whether a compact model can propose scientifically supported terms and relationships for these cases without needing a separate rule for each sentence pattern. Keep the spelling checks in Python and the naming task separate from adapting a model to astronomy prose.

## Asking the model about the science

**The revised offline tool found a name for 16 of 24 projects. Adding the small model produced the same 24 shortlists, including eight empty ones.** We now ship the useful improvements in the default path. The local AI option remains experimental.

Instead of asking Qwen to spell a title, we asked it to copy actions, subjects, modifiers and methods from the description. Python discards absent phrases and tries to assemble a name from words that occur together in a suitable part of the description. For some difficult requests we also asked which method the project uses to study the locked subject. We tested the same construction rules with ordinary words from the brief to isolate how much the model helped.

| Fictional projects | Earlier rules | Revised offline | Revised plus Qwen |
| --- | ---: | ---: | ---: |
| [First five](../examples/briefs.json) and [MIST](../examples/baseline/extra.json) | 6/6 | 6/6 | 6/6 |
| [Strict phrases](../examples/strict.json) | 4/6 | 6/6 | 6/6 |
| [Six additional briefs](../examples/new-briefs.json) | 3/6 | 3/6 | 3/6 |
| [Methods and exclusions](../examples/methods.json) | 0/6 | 1/6 | 1/6 |

The earlier rules are the original proposal function at [e892c06](https://github.com/bacook17/backronym/tree/e892c06). Counts are projects with at least one name passing the spelling and phrase checks. These small sets informed development. They cannot tell us how often astronomers will like the results.

- **TRACE** now produces “Tracking Rapid Afterglow Color Evolution.” The phrase “color evolution of gamma-ray burst afterglows” supplies the word that belongs before the lock.
- **BOLD** now yields “Binning Optical Line Diagnostics.” Qwen put “bin” in its method list. The surrounding sentence shows it acts as a verb.
- **WASP** gives “Wavelet Analysis of Stellar Pulsations.” A focused question returned “wavelet analysis,” which the broad prompt missed as a method. A simple check of the words after “Use” worked as well.
- **WAVE** exposed a risk. One reply listed “wavelet analysis” despite the explicit denial. The focused reply correctly gave “weighted averages.” The program declines to join words across separate sentences here. That also costs plausible names on DIVA, BOSS and RIMS. RING mentions a method used by another group.
- **SAGE, DRIFT and PLANE** still get no names. **TREAT** passes but redundantly mentions both extrasolar planets and exoplanets. Read the actual outputs when judging progress.

The [recordings](../examples/terms/qwen.json) contain the model's reply, prompt digest and elapsed seconds for each call. We used the same Qwen3-1.7B GGUF file, CPU runtime and context length as above, JSON schema, temperature zero, seed 42, and up to 320 output tokens for the general question or 80 for the method question. The median general call on the first 18 projects took 10.86 seconds. Other CPU jobs overlapped, especially for the final six. Timings are indicative only. No model was trained or selected for release.

[Replay all four groups](BASELINE.md#compare-local-term-extraction) without downloading weights. The next test should ask for the **relationship** between a method and its subject, with supporting text. Require a benefit over the inexpensive rules before making a download part of the usual workflow.
