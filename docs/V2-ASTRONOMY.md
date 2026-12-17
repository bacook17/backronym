# Does more astronomy text help?

**17 December 2026.** The same model predicted astronomy text better
after training on more papers. With the same drafts to choose from,
it put a useful name first slightly more often but hid some good
suggestions. Keep the earlier reviewer for the next writing experiment.

## Continuing training on 10,237 more papers

On 248 of 256 held-out papers the new model predicted the text better
than the original astronomy model. Overall perplexity fell **9.14%**
compared with that model and **23.95%** compared with the unadapted
model. Lower perplexity means the model assigned greater probability to
the actual words. Phrasing and vocabulary alone can affect this measure.

| Model on the same excerpts | Loss in nats per token | Perplexity |
| --- | ---: | ---: |
| Qwen3-1.7B | 3.516030 | 33.6506 |
| Trained on 761 abstracts | 3.338097 | 28.1655 |
| Continued on 10,237 more excerpts | 3.242273 | 25.5918 |

### Does it choose better names?

We replayed the [same drafts](V2-WIDE.md#changing-just-the-reviewer) on
200 projects selected before generation. Each writer had supplied a
single batch. We changed only the astronomy reviewer in the
[six-stage workflow](V2-CREATION.md#how-the-models-work-together),
keeping the spelling, ranking formula and two blind Codex readings
fixed. Both readers had to like the same name as written. “Before” and
“after” refer to the two local reviewers. “Offline” and “Codex” identify
who wrote the drafts.

| Outcome | Offline before | Offline after | Codex before | Codex after |
| --- | ---: | ---: | ---: | ---: |
| Spelling-valid drafts | 600 | 600 | 460 | 460 |
| Projects with a useful draft | 8 | 8 | 189 | 189 |
| Projects with a useful name on display | 8 | 8 | 188 | 187 |
| Projects with a useful first choice | 4 | 5 | 177 | 179 |
| Names displayed | 301 | 279 | 446 | 439 |
| Both readers liked | 11 | 11 | 420 | 415 |
| Readers split | 2 | 2 | 13 | 12 |
| Neither liked | 288 | 266 | 13 | 12 |
| Of those, both flagged changed science | 137 | 127 | 2 | 2 |

The offline writer gave the reviewers only 11 jointly endorsed names
across eight projects. Both reviewers kept all 11. The newer reviewer
put one more of them first. On one project, a workspace restart
interrupted the new review. We counted it as a failed request and
continued with the next project. Neither reader liked any draft from
that project. Of the 22 fewer names shown that neither reader liked,
21 came from completed reviews and one from the interruption.

With Codex drafts, the first choice changed on 45 projects. Two gained
a useful first choice and none lost one. The new reviewer hid seven
additional drafts. Both readers liked five of them. One project lost its
last useful option. For context, Codex's own ratings on the same drafts
gave a useful name on 189 projects and a useful first choice on 186.

For 20 of the same projects, we also tested the initials of a known
expansion for that project. We counted these extra requests separately.
Both reviewers kept a useful name on six of them with offline drafts
and all 20 with Codex drafts. Readers were AI assistants. Astronomers
may prefer different names.

### What the model read

We continued the [761-paper model](#a-fresh-start-on-761-abstracts)
on 10,237 additional papers from the [direct collection](V2-COLLECTION.md).
The 10,998 papers include 10,722 marked CC BY 4.0 and 276 marked CC0.
We kept the credits with the private data. The model learned to predict
astronomy prose. Neither project names nor ratings served as labels.

The [excerpt selection rule](V2.md#reproduce-the-larger-astronomy-training-inputs)
took up to 65 consecutive tokens per new paper. The full abstracts have
3,121,653 tokens. Training made 655,104 predictions over the selected
excerpts. This covered more subjects on two CPU threads at the cost of
less context per paper. A separate 256 papers supplied 16,384 predictions
for validation.

### How to repeat the training

Use the private study records for the original source and split checks.
The repository supplies the excerpt selection and spelling checks.
It excludes weights, text, individual drafts and reader judgments.

1. Restore the 761-paper adapter. Freeze Qwen3-1.7B using the local
   Q4_K_M base decoded to BF16. Train the 229,376 FP32 parameters of the
   rank-eight LoRA adapter on query and value projections in the last four
   layers. Use alpha 16 and no dropout.
2. Take one pass in recorded source order, four excerpts per update
   except the last. Exclude padding and never attend across papers.
   Use seed 20261216 and a fresh AdamW optimizer with no weight decay.
   Clip the gradient norm to one. Increase the learning rate linearly to
   0.00005 over 64 steps and apply cosine decay to 0.00001.
3. Save the weights and optimizer state every eight steps. The run resumed
   twice, after steps 1,632 and 2,176. It finished all 2,560 updates in
   35,306 seconds of recorded training time with $0 in added charges.
   Verify the adapter export against the trained parameters.
4. Predict the same 64 tokens per held-out paper with adapters off, then
   with the earlier adapter and finally the new one. Divide total loss
   by 16,384 and exponentiate to get perplexity. Compare each paper's
   loss separately to count improvements.

The first fit used the original unquantized base. All three language
measurements here use the same decoded base. Training data, context length
and numerical precision changed between fits. The comparison cannot
isolate the effect of corpus size alone. The earlier numbers below use
different validation texts.

The private training receipt has SHA-256
`833faff553e107688764a18f0ac2ef3aee95e8c7535c407ac4b84d398c32cb31`.
The language results have SHA-256
`3cb0b864cb2309256229733611653fdc369035d11e06adec533d3e3adae5ef0b`.
To check the saved comparisons, keep each first batch and its two reader
decisions fixed. Replay evaluation and ranking with each reviewer,
including failed and empty attempts. The comparison
records have the following SHA-256 digests.

| Writer | Digest |
| --- | --- |
| Offline | `e4e52c2d631043990a4d3448af4c1f4d913c4fec8d583d212b7989efe9b666e9` |
| Codex | `98dafefe7ca3d1f1af673ef7a2814bcf5b4d205026d0f09de466d8cb98cb5274` |

## Earlier results on full abstracts

**14 December 2026.** Training on 761 abstracts reduced perplexity
by **15.64%** on 83 separate astronomy abstracts. The [first 19](V2-ADAPTER.md)
reduced it by 1.91%. Lower perplexity means that the model assigned more
probability to the actual text. This could reflect vocabulary, phrasing
or style. In the [naming comparison](V2-NAMING.md), that gain did not
translate into more usable suggestions.

## A fresh start on 761 abstracts

We restarted [Qwen3-1.7B](V2-ADAPTER.md#what-changed) with a fresh
adapter. This pass includes the original 19 papers exactly once.
The [direct arXiv split](V2-DIRECT.md) has 742 papers labeled CC BY
4.0 and 19 labeled CC0. The training text came from abstract metadata.
We retained the corresponding credit records. The separate validation
set stayed out of the optimizer. No project names or ratings were used
as teaching targets in this experiment.

We kept the original frozen weights, tokenizer, seed, trainable layers,
learning rate, optimizer and CPU settings. Process the training documents
in manifest order, with one update per abstract. Include every token
after the first in the loss. There were 234,494 input tokens and 233,733
predictions. Training took 12,410 seconds on two CPU threads, about
18.9 input tokens per second. This excludes startup, saving the final
adapter and validation. The run cost $0 in additional compute charges.

We saved progress every 25 updates and at the end. No training restart
was needed. In a fresh offline process, we checked all 229,376 saved
adapter parameters against the final training checkpoint before evaluating
the 83 validation abstracts. Each abstract was scored twice, first with
the adapter disabled, then enabled. We weighted the losses by each
abstract’s number of predicted tokens, 23,555 in total.

## Language results

| Training abstracts | Base loss in nats | Adapted loss in nats | Base perplexity | Adapted perplexity | Abstracts improved |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 19 | 2.619940 | 2.600673 | 13.7349 | 13.4728 | 82/83 |
| 761 | 2.619943 | 2.449891 | 13.7349 | 11.5871 | 82/83 |

The larger adapter also had lower loss than the smaller one on 82 of 83
abstracts when we compared their outputs directly. The repeated base
measurement differed on one abstract by 0.000156 nats. The weighted mean
base loss rose by 0.00000251 nats. These differences were below the
preselected review thresholds of 0.005 nats on any abstract or 0.001
nats overall. We used the paired base from each run.

The first pilot and the larger pass used the same development abstracts.
They overlap in training data too. These measurements are paired checks
on one split. Repeated use limits what they tell us about unseen papers.

## Check the private measurements

Run the following in a private checkout containing the two original loss
files and reports. It uses only the Python standard library. The local
training and evaluation scripts and weights stay private. The
[19-abstract command](V2-ADAPTER.md#reproduce-the-private-test) runs the
smaller experiment only.

```python
from hashlib import sha256
import json
from math import exp, isclose, isfinite
from pathlib import Path

root = Path("data/pilot")
reference = root / "cc0-run"
larger = root / "direct-761" / "evaluation"


def read(folder):
    report = json.loads((folder / "results.json").read_bytes())
    rows = [json.loads(line) for line in (folder / "losses.jsonl").read_bytes().splitlines()]
    assert len(rows) == report["splits"]["validation"]["rows"] == 83
    for i, row in enumerate(rows, 1):
        assert row["row"] == i and type(row["tokens"]) is int and row["tokens"] > 0
        assert all(isfinite(row[k]) and row[k] >= 0 for k in ("base", "adapted"))
    tokens = sum(row["tokens"] for row in rows)
    assert tokens == 23555
    for k in ("base", "adapted"):
        loss = sum(row["tokens"] * row[k] for row in rows) / tokens
        assert report[k]["tokens"] == tokens
        assert isclose(report[k]["loss"], loss, rel_tol=1e-12)
        assert isclose(report[k]["perplexity"], exp(loss), rel_tol=1e-12)
    improved = sum(row["adapted"] < row["base"] for row in rows)
    assert improved == report["improved"]
    ratio = report["adapted"]["perplexity"] / report["base"]["perplexity"]
    print(folder.name, report["base"], report["adapted"], improved, 100 * (ratio - 1))
    return report, rows


first, a = read(reference)
second, b = read(larger)
for field in ("revision", "splits", "torch", "transformers", "peft"):
    assert first[field] == second[field]
assert second["reference_sha256"] == sha256((reference / "losses.jsonl").read_bytes()).hexdigest()
assert [x["tokens"] for x in a] == [x["tokens"] for x in b]
print(sum(y["adapted"] < x["adapted"] for x, y in zip(a, b)))
drift = [abs(x["base"] - y["base"]) for x, y in zip(a, b)]
print(sum(d > 0 for d in drift), max(drift), second["base"]["loss"] - first["base"]["loss"])
```

## What would justify a larger run?

At the measured speed, one pass through the [46,588 training abstracts](V2-COLLECTION.md)
would take about nine days before evaluation. Sequence lengths can change
that estimate. We are holding that run pending a benefit on naming or
scientific accuracy. See the [development targets](V2-PILOT.md#how-to-decide-whether-to-expand).

Compare the unchanged and adapted models on the same six development
projects. Use the same prompts, generation settings, spelling and phrase
checks and blind editorial review for the [title-only](V2-TITLES.md) and
combined trials. Keep errors and empty responses in the project count.
Check whether accurate originals are preserved as well as whether wrong
ones are caught. Reserve the 12 final projects until the settings are fixed.
