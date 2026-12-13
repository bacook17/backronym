# First model comparison

**Keep the offline generator as the default.** In one pass on five fictional astronomy briefs, the frontier agent gave 44 distinct expansions that passed the mechanical checks. The compact local model gave one. A fresh sixth request also exposed a weakness in the revised offline generator. None of these checks measures whether an astronomer would choose a name.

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

## Next implementation decision

Try having the program identify missing initials around a locked phrase and offer words grounded in the brief. For MIST, “Silicate Temperatures” covers ST. The description supplies “maps” and “interstellar” for MI. Test that process on fresh subjects before touching the training budget. Preserve the open-weight training goal and keep astronomy prose adaptation separate from teaching the naming task.
