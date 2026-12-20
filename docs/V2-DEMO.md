# Local astronomy with a connected writer

The private V2 demo can help an astronomer turn a word such as **SIGNAL**
and a short description into a ranked set of names. Two local steps use
our fine-tuned astronomy model. A connected assistant does the writing.
The [fully offline experiment](#fully-offline-experiment) has a much
lower success rate.

## What happened on eight new projects

We chose two plausible projects per target length, five to eight letters,
before seeing the last training results. We used the default allowance of
one internal letter. Each project had one attempt with no repair. All
eight vocabulary lists reached separate Codex writing sessions. All 13
drafts passed spelling, the local reviewer kept 12, and the tool ranked
them. We verified all 24 model tasks against the original inputs.

Two fresh Codex readers judged shuffled spelling-valid names without
knowing the rankings or review decisions. They agreed on the same displayed
expansion on all eight projects, including the first choice on seven.
Only two projects had an agreed name of eight words or fewer. This passed
the preselected demo threshold of four projects across three lengths.
The cases were deliberately plausible and the readers were AI. Use the
[1,000-project comparison](V2-STAGES.md) for broader evidence. The
connected combination produced an agreed name on 819 projects there.

Each workflow uses [the same six steps](DELIVERY-PLAN.md#the-shared-naming-pipeline).

1. **Specification.** Supply an acronym, a brief and the spelling allowance.
2. **Concept expansion.** The local astronomy model sees only the brief.
3. **Generation.** The connected writer sees the full list, original brief,
   target and spelling settings. It supplies one batch of up to five names.
4. **Validation.** Python checks the spelling and removes duplicates.
   Extra words cost points even when using initials only. If no name
   qualifies, the attempt ends here with an empty list.
5. **Evaluation.** The local astronomy model sees only the brief and
   numbered eligible names. It can reject a name or make a mistake.
6. **Ranking.** Python combines spelling (40%) and the review (60%) to
   give one score per name. Check the science before using a result.

## Verify the installation

Use the installed Python package with the `local-v2` extra. Follow the
[Linux CPU instructions](V2-OFFLINE.md) for a machine without network
access. The two required files are the pinned Qwen3-1.7B base
(`base.gguf`) and the astronomy adapter continued on 10,237 excerpts
(`astro.gguf`). Keep them together in a trusted private directory.
The base is available separately. The trained files are private.
An older adapter with the same filename will fail verification.

```sh
python -IB -m backronym.astronomy --bundle ./bundle --check
```

This checks the sizes, hashes and local runtime without opening a
project or running the models. Use a real directory and regular files.
Keep the directory under your control throughout a run. No inference
command downloads missing files.

## Use a writer from Python

```python
from pathlib import Path
from backronym import Request, astronomy

project = Request("TIDES", "Measure infrared emission from dust in supernovae.")

def example_writer(task):
    # A fixed reply demonstrates the interface without contacting a service.
    assert task["stage"] == "generate"
    return {"names": ["Tracking Infrared Dust Emission from Supernovae"]}

result = astronomy.run(project, bundle=Path("bundle"), writer=example_writer)
for name in result["suggestions"]:
    print(name["marked"], name["score"])
print(result["counts"])
```

The example still runs both local astronomy stages. To write new names,
use a callback that follows the supplied `messages` and `schema` and
returns a decoded object. Confirm any costs and sharing of the exact data
before forwarding it. The package itself makes no external request here.
A callback exception, bad vocabulary or missing review stops the attempt.
A successful response can still have zero qualifying names.

## Hand off to an assistant

Use a private UTF-8 JSON record on standard input. The assistant needs the
actual brief. Never include a key, password or manuscript. A connected
assistant sees the project, terms and output. Its account terms apply.
The separate host-only [Skill checker](SKILL.md) keeps the brief out of
its own input.

```json
{"target":"TIDES","description":"Measure infrared emission from dust in supernovae.","max_internal":1,"replies":[]}
```

```sh
python -IB -m backronym.astronomy --bundle ./bundle < project.json
```

The first call returns the writing instructions, fields and schema.
The assistant adds the trimmed original description to the fields in
memory, treats all fields as data and writes once. Keep the original
project unchanged. Set `replies` to two objects in order.

1. `{"terms":[...]}` contains the exact `fields.optional_vocabulary`,
   preserving order, spelling and repeats.
2. `{"names":[...]}` holds the writer's unaltered proposals.

Run the same command with that updated record. The second call validates,
assesses and ranks the names. It returns `stage`, `counts` and
`suggestions`. The command is stateless. The host is responsible for
carrying the same project and terms between calls. Use stdin or private
temporary files and remove them when finished.

## Fully offline experiment

Add the matching `generator.gguf` from the [last training
pass](V2-STAGES.md#did-practice-with-vocabulary-help) and
`writer-tokenizer.json` alongside the two required files. Use a JSON
object with `target`, `description` and optional `max_internal`.
Omit `replies`. Use the same installed Python environment.

```sh
python -IB -m backronym.astronomy --bundle ./bundle --check --offline
python -IB -m backronym.astronomy --bundle ./bundle --offline < offline.json
```

In Python use `astronomy.offline(project, bundle=Path("bundle"))`.
The focused vocabulary prompt and spelling-guided search match the
experimental training comparison. The writer can return up to three
drafts. The same validation, astronomy review and ranking follow. Both
readers liked a displayed expansion on nine of the 61 five-to-eight-letter
projects in that test. Expect awkward names, scientific errors and empty
results. CPU inference can take minutes. Serial results may differ from
batched runs because of rounding.
