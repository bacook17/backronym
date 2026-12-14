# Did either kind of training improve the names?

**14 December 2026.** On [six development projects](../examples/v2/projects.json),
none of the four local models produced a title that both blind AI editors
would use as written. Training on abstracts improved [language prediction](V2-ASTRONOMY.md).
It left the draft pass rate unchanged. Teaching the model to restore or
propose real paper titles reduced that rate in this small comparison.

**Decision.** Keep these adapters private. Do not scale either training
recipe yet. Keep the 12 final projects sealed. [Further checks](V2-DIAGNOSTICS.md) found that
every model approved all six submissions on separate revision controls.
Starting a response directly at the title did not improve the number
of new first drafts that passed the rules.

## What the user would see

For example, the VEIL project measures the velocity of expanding
ionized layers in planetary nebulae. Its proposed name,
“Velocities of Evaporating Ionized Layers”, spells VEIL and includes
the required words. Evaporation is a different claim. All four local
conditions accepted it. They also accepted the two other inaccurate
originals. The assistant simulation flagged all three.

Each condition made one attempt per project. We counted every draft
the model supplied. All 24 local responses were readable and contained
drafts. The checker removed drafts that failed spelling or phrase rules.
The application then used the model’s assessment and removed repeats
before showing suggestions.

| Condition | Drafts | Discarded by rules | Passed | Repeats among passes | Shown | Projects with suggestions | Projects with a usable suggestion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unchanged | 27 | 20 | 7 (26%) | 1 | 6 | 2/6 | 0/6 |
| Astronomy | 27 | 20 | 7 (26%) | 1 | 6 | 2/6 | 0/6 |
| Titles | 29 | 27 | 2 (7%) | 1 | 1 | 1/6 | 0/6 |
| Astronomy then titles | 30 | 29 | 1 (3%) | 0 | 1 | 1/6 | 0/6 |
| Codex simulation | 8 | 0 | 8 (100%) | 0 | 8 | 6/6 | 6/6 |

**Usable** means both AI editors would keep at least one displayed
suggestion without editing. Two fresh editors independently read the same
19 distinct project and title pairs without model identity, rank or
score. They agreed on keeping seven of the eight simulated assistant
titles and none from the local models. They both flagged unsupported
scientific claims in three distinct titles. Counting those titles each
time they appeared gives 1/6, 3/6, 1/1 and 1/1 of the displayed titles
in the four local rows respectively. A title can also fail editorial
review for awkward wording or lack of clarity.

The first analysis reused earlier decisions for the eight identical
assistant titles. Both earlier editors kept all eight. With fresh votes
the top choice was usable for five projects instead of six. Both analyses
gave the same project coverage in the table. These judgments are a
development aid. There was no user study or live provider request.

## Where spelling broke down

| Local condition | Wrong initial | Exceeded allowance for internal letters | Missing required phrase |
| --- | ---: | ---: | ---: |
| Unchanged | 8 | 12 | 12 |
| Astronomy | 10 | 10 | 12 |
| Titles | 19 | 8 | 10 |
| Astronomy then titles | 21 | 8 | 13 |

A missing phrase can coincide with a spelling failure. Do not add these
columns. Despite matching counts in the first two rows of the main table,
only one displayed title was common to both runs.

## How we compared them

We used the [pinned Qwen3-1.7B checkpoint](V2-ADAPTER.md) in BF16 on
two CPU threads. The [761-abstract run](V2-ASTRONOMY.md) supplied the
astronomy adapter. For each title experiment we ran one pass through
the same [200 examples](V2-TITLES.md#selection-for-the-private-trial),
starting from the unchanged model or continuing from the astronomy
adapter with a fresh optimizer. Both used the same LoRA configuration
and learning rate as the astronomy run. Only the 1,882 source title
tokens contributed to the title loss. Training took 7,092 and 6,771
seconds respectively. Total additional spending was $0.

We reloaded each adapter in a fresh process with network connections
blocked and checked the saved tensors. Each local model saw the same
three creation and three revision requests, in fresh contexts.
We disabled thinking, used greedy decoding with seed 42 and allowed
896 new tokens per project in a 4,096-token context. We appended
the response schema as text to each system message. The runtime did
not enforce a grammar. Generation took 21.5 to 23.5 minutes per local
condition across the six projects. This is a research test on CPU.

For the reference we gave the same system and user messages to six
isolated Codex sessions, one per project, with no feedback or retries.
Those sessions have different surrounding instructions and decoding.
Keep this simulation separate from provider measurements and from the
[earlier quantized trials](V2-BASELINE.md).

The title training examples supply the start of the first suggestion
with the question already empty. They omit the appended schema. In
all 24 local responses the model wrote a nonempty question before
proposing a title. The training examples also provide no ratings,
scientific verdicts or later suggestions. This leaves several possible
reasons for poor transfer.

## Replay the private comparison

Use the original private recordings with the checker at `18eab4e`.
From the repository root set `PYTHONPATH=src:tools` and run this
read-only check. It verifies the project suite and input fingerprints,
replays the application and checks the local table counts. The raw
responses, model files and review packets stay outside Git.

```python
from collections import Counter
from pathlib import Path

from backronym import Request, hosted
from v2 import PROJECTS, evaluation_projects, load, mechanical_checks, prompts

projects = evaluation_projects(PROJECTS)
suite = prompts(projects)
runs = ["base", "direct-761", "title-names-only", "title-combined"]
expected = [(27, 7, 1, 6, 2), (27, 7, 1, 6, 2), (29, 2, 1, 1, 1), (30, 1, 0, 1, 1)]
for stage, target_counts in zip(runs, expected):
    run = load(Path("data/pilot") / f"names-{stage}.json")
    assert run["stage"] == stage and not run["failures"]
    assert run["prompt"]["source_suite_sha256"] == suite["suite_sha256"]
    assert run["prompt"]["token_ids_sha256"] == (
        "11b42ec594e79792e02f845bac8f282742c51a8bfafed084fada41621c9197ad")
    assert run["replies"].keys() == suite["cases"].keys()
    totals, failures = Counter(), Counter()
    for project in projects:
        fields = dict(project)
        original = fields.pop("original", None)
        request = Request(**fields)
        reply = run["replies"][project["target"]]
        result = hosted.replay(request, reply, original=original)
        passes, issues = mechanical_checks(request, reply["reviews"])
        assert sum(passes.values()) == result["counts"]["passed"]
        totals.update(result["counts"])
        totals["projects"] += bool(result["suggestions"])
        failures.update(issues)
        if original:
            assert reply["original"]["faithful"] is True
    repeats = totals["passed"] - totals["distinct"]
    assert (totals["returned"], totals["passed"], repeats,
            totals["shown"], totals["projects"]) == target_counts
    print(stage, dict(failures))
```
