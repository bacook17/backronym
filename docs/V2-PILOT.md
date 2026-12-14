# A decision for the first private V2 pilot

**Recommendation for Ben, 13 December 2026.** Test name construction first.
The [unchanged local model](V2-BASELINE.md) missed hard requirements on
18 of 20 drafts. Learning more astronomy terms alone may leave that problem
untouched. Four worked examples yielded no usable titles. [Enforcing the
initials](V2-BASELINE.md#can-the-model-write-a-usable-title-if-we-enforce-the-initials)
yielded one usable first choice. Both local conditions still fell short
of the proposed three-project target. The local model also accepted all
three scientific errors on the separate revision controls with the plain
prompt. Include accurate and inaccurate originals in any naming pilot.
Keep the [astronomy-language experiment](V2-DIRECT.md#first-language-baseline)
separate.

The [matched input comparison](V2-BASELINE.md#does-matching-the-proposed-training-prompt-change-the-result)
also yielded one usable first choice with the initials rule. It changed
from SPIN to DUST. Use ordinary decoding as the primary comparison for
the pilot, preserving the user's spelling budget. Keep the initials
experiment as a separate diagnostic on public cases.

## Original pilot proposal

1. **Checkpoint.** My first choice for a controlled pilot is the pinned
   [Qwen3-1.7B upstream checkpoint](V2-PREFLIGHT.md#candidate-checkpoints).
   We have checked its actual tokenizer and chat template. Compare the
   unmodified upstream model and an adapted copy at the same precision.
   The existing third-party quantized file gives an additional laptop
   reference. Quantization and runtime can change results. If download
   size dominates, the published BF16 weights total 1.503 GB for 0.6B
   versus 4.064 GB for 1.7B. Both tokenizers passed the same pilot
   length and template checks. Neither weight download fits the
   1.31 GB free on the test machine at the time of the check.
2. **Compute.** Prefer an existing GPU with no new charges. Our test
   environment has two CPU cores, 8 GiB of memory and no visible GPU.
   It can measure quantized inference. It cannot establish GPU training
   cost or fit. If hardware is available, propose a ceiling of one
   GPU-hour including setup, a longest-input test, training and evaluation.
   Record peak memory and time on the longest example first. Stop if the
   projection exceeds the cap. A rented GPU would require a fresh quote,
   an explicit dollar ceiling and Ben's approval.
3. **Training.** Once eligible examples and a checkpoint are agreed, propose
   one trial pass with a disposable low-rank adapter that updates a small
   set of parameters while keeping the base weights fixed. Predict only
   the assistant reply. Keep the original weights available as a control.
   A tiny pass tests the pipeline. It cannot establish general performance.
   Review the results before another run.

**Update, 14 December.** Ben approved staged Qwen3-1.7B training and
raised the initial $10 ceiling to **$50 total**. The [first astronomy
pass](V2-ADAPTER.md) cost $0. Keep private material local. Track charges
and outstanding commitments against the single ceiling, including setup
and storage. Obtain separate approval for any private transfer.

## What happens after the first 19 abstracts?

The first experiment tests whether training, saving and reloading work.
The following estimates assume one pass at the first run's effective
rate of 17.2 input tokens per second. They exclude validation, generating
names, editorial checks, preparation, retries and hardware changes.
Longer inputs can change the rate or exceed memory limits.

| Experiment | Training data | Estimated CPU time | Decision |
| --- | --- | ---: | --- |
| Astronomy | All 761 direct training abstracts, 234,494 tokens | 3.8 hours | Start again from the unchanged model. Check the same 83 validation abstracts and usability of names. |
| Naming | Aim for 250 reviewed conversations, roughly half creation and half revision | 3.1 hours | Start independently from the unchanged model. Check spelling, useful first choices and science. |
| Combined | Same conversations after astronomy training | Another 3.1 hours | Keep the astronomy stage only if it helps names or scientific accuracy. |
| Larger experiments | Up to 1,000 conversations or the [larger direct collection](V2-COLLECTION.md) | About 12 hours per 1,000 conversations or 9.6 days for all 46,588 abstracts. | Expand only if the smaller trials justify it. |

The 30 fixtures average 767 input tokens, our planning assumption for
naming. Only answer tokens would contribute to that training loss.
No teaching conversations are cleared by this timing exercise.
Use the [source review](V2-SOURCES.md) before selecting data. Include
both correct originals and plausible errors, locks and flexible spellings.

The new direct collection has 14.27 million input tokens. Even one
full pass in seven days would require 24 tokens per second before
allowing time for evaluation. If the longest input cannot fit or a
pass would consume the week
without time to evaluate, benchmark a GPU on permitted inputs or reduce
the sample. Measure sustained throughput and peak memory before paying
for a long job. A faster machine can fit more trials into the week. It
cannot fix poor names at the same settings.

Compare each stage with the [same tests](#how-to-decide-whether-to-expand).
The 83 abstracts are for development. Use independent evaluation for
claims after tuning. A lower loss on these abstracts alone does not
justify scaling the astronomy experiment.

## How much would a small pilot cost?

**Prefer an existing GPU.** If none is available, a single 24 GB L4 on
Hugging Face Jobs is a plausible fallback for a small adapter test.
Its listed GPU charge for 60 billable minutes is about **$0.80**.
This estimate covers one attempt. It does not establish fit, speed or
the cost of the full comparison. Keep the private data here until Ben
approves both the transfer and the spend.

| Option | GPU memory | Temporary disk | 30 min | 60 min |
| --- | ---: | ---: | ---: | ---: |
| Existing suitable machine | Check locally | Check locally | No rental | No rental |
| Hugging Face Jobs `l4x1` | 24 GB | 400 GB | $0.40 | $0.80 |
| Hugging Face Jobs `a10g-small` | 24 GB | 110 GB | $0.50 | $1.00 |

We checked the [public hardware catalog](https://huggingface.co/api/jobs/hardware)
and [billing rules](https://huggingface.co/docs/hub/jobs-pricing) on
13 December 2026. Multiply 13,333 or 16,667 microdollars per minute by
the number of billable minutes, then round to cents. Starting and running
time count. A positive credit balance is required. Check current rates,
minimum account funding, taxes and any storage charges before booking.
A low compute estimate might still require a larger cash outlay.

For an initial rented benchmark, reserve at most $1 from the total
ceiling and use the L4 only if the estimate fits, including any extras.
Skip the rental if it requires a larger top-up. Use
[one attempt and a 60-minute timeout](https://huggingface.co/docs/hub/jobs-configuration),
no public ports and no automatic retries. A timeout limits duration.
Check the budget separately. Allow for setup, the longest-input test,
an evaluation and a private save. [Job storage is temporary](https://huggingface.co/docs/hub/jobs-training).
Confirm private, access-restricted input and output locations before
starting. A local folder mount uploads its contents. Stage just the
approved files, excluding answer keys and the final evaluation set.
Never upload the workspace or the entire data directory.

### Would 24 GB suffice?

Try a small adapter with the base weights frozen. The published BF16
weight files total about 4.06 GB. A full update of all
[1.7 billion parameters](https://huggingface.co/Qwen/Qwen3-1.7B/blob/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/README.md)
could use about 31 GB for model and optimizer state alone.
That estimate assumes 2 bytes for a
BF16 weight, 4 for a master copy, 4 for a gradient and 8 for two optimizer
moments per parameter. Other implementations differ.

The [pinned configurations](V2-PREFLIGHT.md#candidate-checkpoints)
use a vocabulary of 151,936. If a trainer materializes a full FP32
output tensor, a batch of four 1,024-token sequences needs another
`4 × 1,024 × 151,936 × 4` bytes, about 2.49 GB, for that tensor.
Begin the fit test with one sequence. Include temporary buffers, saved
activations, adapter state and the optimizer step in peak memory
measurements. None of these GPU estimates has been benchmarked.

## What fits, and what can we use?

A private check combined six public fixtures with 24 new fictional examples
and tested the formatting on 15 generations and 15 revisions. All 38
suggestions passed spelling and wording checks. In the revision examples,
seven originals were marked accurate and eight were marked inaccurate. Keep
the examples private for development. They still need a rights review
before any use as training data.

| Separate input | Sequences | Input tokens | Predicted tokens | Extra padding at batch size 4 |
| --- | ---: | ---: | ---: | ---: |
| Direct astronomy pilot, training candidate | 761 | 234,494 | 233,733 | 81,675 |
| Direct astronomy pilot, validation only | 83 | 23,638 | 23,555 | 10,311 |
| Naming fixtures | 30 | 23,012 | 2,739 | 918 |

We used the [pinned 1.7B tokenizer](V2-PREFLIGHT.md#check-a-tokenizer-without-loading-weights),
a limit of 1,024 and thinking disabled. The longest training abstract
took 666 tokens, the longest naming conversation 845. The input order
was unchanged. At batch sizes 1, 2, 4 and 8, the number of prediction
targets stayed constant. At size 4 the astronomy pass would process
316,169 positions including padding. At an illustrative 250 padded
positions per second this part alone would take about 21 minutes.
Actual throughput, memory, validation and checkpoint costs are unknown.

For an offline replay, follow the [direct source check](V2-DIRECT.md)
and [naming preparation](V2.md#reserve-a-private-test-before-adding-new-teaching-examples)
with the original private teaching file.

```sh
python tools/v2_preflight.py data/preflight-tokenizer --max-length 1024 --disable-thinking \
  --naming data/naming-candidate.json --projects data/reserved-projects.json \
  --direct --prose data/direct/splits
```

Use the encoders in
`tools/v2_tokens.py`, then `summarize_batches` in `tools/v2_batches.py`
separately on each stream with the tokenizer's padding ID. The private
teaching row digest is
`178d9182d685ce4169a900cee23e6c53f840cebec2b8823f332c1a106e66d3d6`.
The numbers above cannot be reproduced from the six public fixtures alone.

- **Astronomy.** Prefer the directly acquired, independently checked
  arXiv sample for the small trial. Keep the two splits separate.
  The reviewed v316 snapshot includes all 844 papers. The newer direct
  training pool includes the 761 training papers and excludes all 83
  validation papers. Never combine collections or reuse validation records. Check [access and credits](CORPUS.md#access-licenses-and-sharing)
  again before scaling up or distributing anything.
- **Naming.** The [source audit](V2-SOURCES.md) matched all 30 conversations
  to their source files. No training grants were documented. The 24 new
  fictional examples were generated with AI assistance.
  [Source terms](V2-SOURCES.md#can-we-use-the-ai-assisted-examples)
  require review. Prefer independently human-authored examples with
  documented permission if reuse is unclear. Keep comparison responses
  out of training.
- **Distribution.** Both upstream checkpoints carry Apache 2.0. Check
  tokenizer, notices, adapter and conversion terms before choosing a
  weight license. Software, data and model rights are separate.

## How to decide whether to expand

As a proposed development target, require both blind editors to keep the
top suggestion on at least three of the six public development projects
(three generation and three revision). Aim for two more successes than
the better of the two matched unadapted local runs, with or without
worked examples. The frontier run is a separate reference. If an untuned
approach already clears the three-project mark, reassess whether to adapt
at all before investing in a trial. Test original-name judgments on the
six separate [revision controls](V2-BASELINE.md#can-an-assistant-recognize-an-already-accurate-name).
Accept all three accurate names and flag at least two of three incorrect ones.
Count missing assessments as failures. Also report how often both
judgments are correct on the [six paired development cases](V2-SCIENCE.md).
The small model passed all six earlier controls when asked only about
science, then accepted every title in this additional check. These small
counts help decide whether to invest further. They cannot support a
release claim.

Freeze settings before evaluating the 12 separate unseen projects. Compare
the base, astronomy-only, naming-only and combined checkpoints against
a frontier reference, using the same constraints and blind editorial
rubric. Report coverage, discarded drafts, false alarms and missed errors.
Recheck the chosen export on a clean offline installation.
