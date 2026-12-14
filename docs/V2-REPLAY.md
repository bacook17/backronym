# What did the model learn from 200 titles?

**14 December 2026.** The trained models assigned higher probability to
the wording of all 40 titles we set aside. Yet when starting a new
title the model trained on both astronomy and titles got the first
letter right less often than the unchanged model. The benefit on the
training exercise did not carry over to
[writing useful names for six short briefs](V2-NAMING.md).

## Which skill improved?

Imagine the answer starts with “Mapping Atmospheric Pressure”. To
score “Pressure” we supply the correct preceding words, even if the
model would have started with “Monitoring”. This measures how well
the model predicts the next piece of a reference answer. It gives
no credit for equally good alternatives and cannot tell us how often
a complete name would be usable.

We tested all [40 inspected examples](V2-TITLES.md#selection-for-the-private-trial)
excluded from the 200 training rows, including those on which reviewers
disagreed. All 250 papers had distinct arXiv IDs after removing version
numbers. No ID matched the 761 training abstracts or 83 validation
abstracts. These are development results. The 12 final projects remain
sealed.

| Model | New titles, perplexity | Repairs, perplexity | All titles, perplexity | Correct first letter on new titles | Correct first letter on repairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unchanged | 32.28 | 20.97 | 26.08 | 20/21 | 19/19 |
| Astronomy | 10.44 | 7.57 | 8.91 | 20/21 | 19/19 |
| Titles | 3.78 | 2.23 | 2.91 | 14/21 | 18/19 |
| Astronomy then titles | 3.71 | 2.10 | 2.80 | 12/21 | 18/19 |

Lower perplexity means the model predicted the reference text better.
The three adapted models each improved on the unchanged model for
every title. All 160 measurements completed. The first-letter check
uses the most likely first token with no forced initial. Repairs are
easier on that check because the original still contains the right
first word. All descriptions include every content word of the
reference somewhere in the abstract. Compare this with
[short requests](V2-BRIEFS.md).

## Recheck the numbers privately

Use the same pinned BF16 models and [title encoder](V2-TITLES.md).
Score each example in a fresh context with the training prompt and
the fixed response prefix up to the first title. With `n` title tokens,
take the last `n + 1` logits and discard the last position. Compare
the remaining logits in FP32 to the corresponding `n` reference
tokens by cross entropy. Exclude the entire prompt and any trailing
JSON. Decode the first predicted token alone without trimming and
compare its leading ASCII letter to the target ignoring case. Count a
missing letter as a failure.

The following checks the private recordings without loading weights.
Run from the root of the private comparison checkout with
`PYTHONPATH=src:tools`. Keep original recordings, temporary model paths
and review decisions outside Git.

```python
from math import exp, fsum
from pathlib import Path
from v2 import digest, load

root = Path("data/heldtitles")
keys = {str(i) for i in range(40)}
for stage in ("base", "direct-761", "title-names-only", "title-combined"):
    record = load(root / f"{stage}.json")
    assert record["stage"] == stage and not record["failures"]
    assert record["control_sha256"] == digest(load(Path(f"data/pilot/names-{stage}.json")))
    rows = record["replies"]
    assert rows.keys() == keys
    if stage == "base":
        reference = rows
        data_hash = record["dataset_sha256"]
    else:
        assert record["dataset_sha256"] == data_hash
        assert all(rows[k]["loss"] < reference[k]["loss"] for k in keys)
    for task, size, tokens in (("create", 21, 186), ("repair", 19, 182), ("all", 40, 368)):
        group = [r for r in rows.values() if task == "all" or r["task"] == task]
        assert len(group) == size and sum(r["tokens"] for r in group) == tokens
        loss = fsum(r["loss"] * r["tokens"] for r in group) / tokens
        print(stage, task, round(exp(loss), 2), sum(r["initial"] for r in group))
```

## Will a fresh offline process give the same answer?

We replayed the first public request, TIDE, once for each local
condition in the same Linux workspace. Each process used an empty
home directory, no project imports, the existing pinned dependencies
and local base weights. Socket creation and connections were blocked.
We verified the model files and tokenized prompts against their
original hashes. Only the adapter configuration copies changed.
We replaced a machine-specific path with the upstream model ID and
revision, and loaded the base explicitly from local files. The adapter
tensor hashes were unchanged.

| Model | Original response tokens | Offline replay tokens | Same tokens and text |
| --- | ---: | ---: | --- |
| Unchanged | 335 | 394 | No |
| Astronomy | 404 | — | Interrupted |
| Titles | 409 | 409 | Yes |
| Astronomy then titles | 345 | 345 | Yes |

Both title adapters reproduced the original answers exactly, including
the end token. The astronomy run was interrupted before it wrote its
output. We retained the failure. The unchanged baseline differed
without loading an adapter. We did not use replay outputs to replace
any [original quality results](V2-NAMING.md).

These checks cover one input in the research runtime. A fresh operating
system, a quantized export and a user installation still need separate
verification. An identical answer can still be a poor name.

### Can we locate a difference without generating another name?

We scored the first 128 recorded response tokens from the unchanged
model. At each position we recorded the model's highest-scoring choice,
then forced the original token as input to the next step. We checked
that re-encoding the original answer plus its end token reproduced
the original token hash. The four fresh processes used two Python
environments, in order A, B, B, A. A included the project imports.
B used isolated imports. Both used empty homes, the same verified files
and two CPU threads with seed 42.

All four processes preferred the same token at each of the 128
positions. Each disagreed with the original recording only at position
seven. The preferred token led the recorded one by 0.5 in the model's
raw score. The full score vectors had identical hashes in three
processes and different hashes at every position in the fourth.
The original run did not record the score vectors. These observations
cannot identify the cause of the different answer. Future runs should
preserve the original output along with input and model hashes, even
with greedy decoding.
