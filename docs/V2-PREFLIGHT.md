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

## Match the actual local prompt to the training format

On 13 December 2026 we compared the **token IDs immediately before
generation** with the prefix used by the naming encoder. The default local
GGUF prompt was four tokens shorter on every example. The upstream
tokenizer with thinking disabled inserted an empty thinking block after
the assistant marker. The default local runtime ended at that marker.
Having identical system and user messages had hidden the difference.

For a matched experiment, install the optional local runtime and the
tokenizer dependencies above in the same environment. Use a trusted local
GGUF and its corresponding upstream tokenizer. This option is for the
research recorder only. No download or remote service is needed.

```sh
python tools/v2_local.py /path/to/trusted.gguf base data/matched-base.json \
  --match-tokenizer data/preflight-tokenizer
```

The option sets `enable_thinking=False` in the embedded chat template
and in the upstream tokenizer. It checks the end token, every input ID
and space for the entire reply before the first prediction. The recorder
uses the verified prompts and saves their combined digest, both template
hashes, vocabulary fingerprint and Transformers version. Repeat the check
for each new export. Use the same setting for both sides of a local
comparison. The original recordings remain unchanged.

We checked this offline with llama-cpp-python 0.3.38, Transformers 4.57.3
and the [baseline GGUF](V2-BASELINE.md#reproduction-and-limits). With
the model in vocabulary-only mode, we intercepted the prompt token lists
at `create_completion`, before inference. We compared them with the IDs
from `apply_chat_template` using `add_generation_prompt=True`,
`enable_thinking=False` and `tokenize=True`. For the 30 prepared naming
examples we also checked these IDs against the masked prefix returned
by `encode_naming`. We passed only the system and user messages from
those examples to the local formatter.

| Conversations | Default exact matches | Matched setting |
| --- | ---: | ---: |
| Prepared naming examples | 0/30 | 30/30 |
| Public development prompts | 0/6 | 6/6 |
| Public prompts with worked examples | 0/6 | 6/6 |

For the plain public projects the matched prompt token digest is
`77300244381ff16d498aa05c5326a807d741bab772b71f132c4694b29eba0243`.
The initials experiment also matched all six and had the same digest.
The spelling rule changes decoding only. These checks establish input
compatibility on the tested conversations. Whether this changes the
quality of the names requires a separate experiment.
