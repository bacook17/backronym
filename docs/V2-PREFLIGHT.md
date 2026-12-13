# What would a training run have to fit?

This is an offline sizing exercise for two **options**. Neither is selected. We
have changed no weights. The six teaching examples check the data path and
provide too little material for reliable instruction tuning.

## Candidate checkpoints

| Upstream instruction model | Authors' parameter estimate | BF16 parameters only, approximate | Main question |
| --- | ---: | ---: | --- |
| [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca) | 0.6 billion | 1.2 GB | Can a model this small preserve the measurement and follow spelling rules together? |
| [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e) | 1.7 billion | 3.4 GB | Does adapting the family we already tried on CPU give enough quality to justify the larger download? |

The memory column uses two bytes per parameter, decimal units, before
activations, gradients, optimizer state, runtime overhead or quantization.
Neither figure estimates a GPU requirement. Begin any approved pilot by
measuring a short run at the longest intended input, including peak memory
and validation time. The old [GGUF baseline](TRIALS.md) comes from a
third-party conversion. Its outputs do not establish the performance of either
full-precision checkpoint.

Both pinned repositories supplied identical Apache 2.0 license text on
13 December 2026 (SHA-256
`832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e`).
Keep that license, applicable attribution and notices and document changes in
any distribution. Review the exact tokenizer, base, adapters and conversion
before release. Data access is a separate [open issue](CORPUS.md#access-licenses-and-sharing).

## Check a tokenizer without loading weights

Use an isolated environment with the checkout installed. For this measurement
we used Transformers 4.57.3, tokenizers 0.22.2 and Jinja2 3.1.6. The optional
packages stay outside the user application. Place only `config.json`,
`tokenizer_config.json` and `tokenizer.json` from the pinned 1.7B repository
in a trusted local directory. The vocabulary file SHA-256 was
`aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`.

```sh
python tools/v2_preflight.py data/preflight-tokenizer --max-length 4096 --disable-thinking
python tools/v2_preflight.py data/preflight-tokenizer --max-length 16384 --disable-thinking \
  --prose data/astronomy-v316/reviewed/candidate3-splits
```

Use a high ceiling to measure lengths before choosing a context window.
The reader refuses to clip a training answer or discard an overlong example.
It reports only counts, lengths and fingerprints. The prose option checks the
original split and both credit files before measuring either partition.
No tokens are written out.

### What changed when we tested the real template

The default 1.7B template inserts an empty thinking block before a completed
answer and omits it in the generation prompt. That breaks the boundary where
the training label should begin. The encoder correctly stopped. Explicitly
passing `enable_thinking=False` to **both** calls made their prefixes identical.
Recheck this behavior for every tokenizer and serving runtime. The GGUF
runtime can ship a different template.

All six naming conversations then fit within 779 tokens. Across them the
tokenizer counted 4,441 input tokens, of which only 435 were prediction
targets. That is how the program can use the project description as context
without training the model to reproduce the instructions. A 512-token limit
would cut every example. Most of the computation still processes the prompt.

## How much prose would a pilot process?

The complete local preflight on 13 December used the pinned 1.7B tokenizer
and the reviewed candidate. Its count excludes padding. An actual batch
can cost more because it may pad shorter sequences.

| Partition | Abstracts | Input tokens | 95th percentile length | Longest | Over 512 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Candidate training | 52,298 | 15,906,425 | 462 | 732 | 842 |
| Validation | 5,839 | 1,769,947 | 459 | 674 | 91 |

A context of 1,024 tokens fits every individual passage and all six teaching
examples in this check. Recheck lengths as examples grow. A full pass over
the astronomy training candidate would predict 15,854,127 tokens. Each
standalone sequence uses its first token as context. The validation reader
keeps all 1,764,108 prediction targets in that partition out of training.

### Compute sensitivity

Measure sustained useful input tokens per second across complete steps,
including padding overhead. Divide 15,906,425 by that rate and by 3,600 to
estimate hours per training pass. Multiply by the actual hourly price. For
example, at a hypothetical $1 per GPU hour the following scenarios apply.

| Effective tokens per second | Time per pass | Illustrative cost |
| ---: | ---: | ---: |
| 250 | 17.67 h | $17.67 |
| 1,000 | 4.42 h | $4.42 |
| 4,000 | 1.10 h | $1.10 |

These are planning scenarios. No GPU was rented or benchmarked. Add setup,
validation, naming runs, retries, storage and conversion before budgeting.
A small approved pilot should measure time and memory before a longer run.
