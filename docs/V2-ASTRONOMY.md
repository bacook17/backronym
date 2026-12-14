# Does more astronomy text help?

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
