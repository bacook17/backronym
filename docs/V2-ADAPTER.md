# First private astronomy adapter

On 14 December 2026 we trained a small adapter on the approved
Qwen3-1.7B checkpoint. It learns to predict the next token of an
abstract. A separate experiment is needed to teach naming and revision.
There was no rental, private data transfer or use of a paid API.
The revised training ceiling is $50 total, including the original $10.
Recorded spending is **$0**.

We did the astronomy check first because the
[30 naming examples](V2-SOURCES.md) still need a decision on reuse.
The [direct arXiv sample](V2-DIRECT.md) has 761 training candidates
and 83 validation passages. We used only the 19 training papers with
CC0 paper labels for a low-cost test of the training path. This is
a small slice of the available metadata. There is no expectation
that a few thousand tokens will teach the domain.

## What changed

The original 1.7B model stayed frozen in BF16. We used rank-8 LoRA
with scale parameter 16 and no dropout, on the query and value
projections of layers 24–27 (zero-based). The optimizer updated
229,376 FP32 adapter parameters. Each of 19 abstracts generated a
single update, in source order. The model used all 6,185 predictable
tokens. No passage was truncated or joined to another. We set seed 42,
AdamW learning rate 0.0001, zero weight decay and gradient norm cap 1.

The run took about six minutes from model loading through training on
two CPU threads. The original weights did not fit on the remaining
local disk. We verified the [upstream files](V2-PREFLIGHT.md#candidate-checkpoints)
in a private temporary memory filesystem and loaded them there. Training
ran with socket creation and connection attempts blocked. The small
adapter file needs the exact base model to work.

## Evaluation

Use the same upstream BF16 source files, tokenizer, CPU runtime and
passage order for both conditions. The earlier quantized GGUF scores
belong to a different comparison. Reload the saved adapter, check its
tensors and compare a probe loss with the in-memory model. Evaluate
each of the 83 validation abstracts once with the adapter disabled and
once with it enabled. Weight each mean negative log likelihood by the
number of tokens after the first, then exponentiate the overall mean
to obtain perplexity. Lower is better on these exact inputs.

The adapter assigned higher probability to the actual text in 82 of
83 abstracts. Across 23,555 predicted tokens, perplexity fell **1.91%**.
The starting checkpoint may have seen some papers in pretraining.
Even a consistent change here could reflect the style of an abstract.
This test does not measure factual accuracy or the ability to invent a
useful project name.

| Same 83 validation passages | Mean loss in nats | Perplexity |
| --- | ---: | ---: |
| Unchanged Qwen3-1.7B, BF16 | 2.619940 | 13.7349 |
| Same model plus the 19-abstract adapter | 2.600673 | 13.4728 |

Validation stopped after 46 paired measurements. We preserved the
original file and loaded the same checkpoint and adapter in a new
process. The losses on abstracts 1 and 46 matched exactly in both
conditions. We continued with abstract 47 and counted each abstract
once. No training was repeated. The original process measured
1,631 seconds from model loading through row 46, including 361 seconds
through training. Recovery took 833 seconds including reload and
checks. These timings exclude downtime and the additional verification
below.

During the original reload, PEFT warned about an existing adapter
configuration on the in-memory base. The saved adapter tensors
matched the pre-save tensors. We also checked the original model in
a fresh process before loading any adapter, then repeated the check
with only the saved adapter enabled.

The first fresh-process test stopped on a difference of 0.000156 nats
in the unchanged model's first abstract. We retained that failed check.
A further test used a new process and the same local files. It matched
all nine checks exactly on abstracts 1, 2 and 83, testing the original
before loading the adapter, with it enabled and with it disabled.
We have not isolated the cause of the earlier discrepancy. Do not
assume bitwise reproducibility across processes. For the larger run,
record differences in the repeated baseline separately and compare
the two conditions within the new run.

The [larger comparison](V2-ASTRONOMY.md) started again from the unchanged base on all
761 direct training abstracts. This includes the original 19, so the
two runs are separate comparisons with the same starting point.

The [12 unseen naming projects](V2.md#reserve-a-private-test-before-adding-new-teaching-examples)
stay sealed. Test spelling, phrase preservation, scientific errors and
editorial acceptance separately before drawing conclusions about names.

## Reproduce the private test

This command performs training. Obtain approval for a new run. Use
Python 3.12 on x86-64 Linux with CPU PyTorch 2.8.0+cpu, Transformers
4.57.3, PEFT 0.17.1, Accelerate 1.10.1, tokenizers 0.22.2, safetensors
0.8.0 and numpy 2.5.5. Keep the dependencies separate from the
ordinary BACKRONYM install. Use a private directory containing only
the six files listed in `tools/v2_pilot.py` from
[the pinned revision](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e).
The program verifies every file by SHA-256 before model loading and
checks the direct split manifest and both credit files.

```sh
umask 077
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src
python tools/v2_pilot.py "$SNAPSHOT" data/direct/splits data/cc0-run
```

Keep this output under ignored `data/`. The program refuses to overwrite
a previous directory. `inputs.json` records the conditions. `trained.json`
records the completed updates and the digest of the weights in `adapter/`.
Each pair of validation losses appears in `losses.jsonl`. Only a complete
comparison writes `results.json`. Retain interrupted attempts. This private
adapter is neither an application release nor a standalone model.
