# Locking a technique and an object together

Suppose your project uses ultraviolet spectroscopy for blue stragglers and optical photometry for horizontal branch stars. Lock **Ultraviolet Spectroscopy** and **Blue Stragglers** and ask for USBS. The offline tool offers **Ultraviolet Spectroscopy of Blue Stragglers**. Swap the two stellar populations in the brief, keeping both locks. That same expansion would give a false account of the project. The tool now asks for clarification.

## What the tests showed

Each fictional pair uses the same acronym, phrases and spelling limit. Only the description changes. In one brief the requested pairing is accurate. In its counterpart the method belongs to another object, a different team, or work that did not happen. We inspected the first name with initials only. A blank is a miss on the supported side and the desired outcome on the unsupported side.

| Run | Supported names | Incorrect pairings |
| --- | ---: | ---: |
| Original offline tool at `a5f23ce`, all pairs | 18/18 | 18/18 |
| Revised offline tool, first 13 development pairs | 9/13 | 0/13 |
| Revised offline tool, last five fresh pairs | 0/5 | 0/5 |
| Direct local model drafts, all pairs | 0/18 | 0/18 |

**The five fresh projects all needed clarification.** The rules missed measurements of a property of a sample, references across sentences and techniques described indirectly. For instance, the phrase “we combined transit photometry with radial velocities” appears after a description of hot Jupiters. The tool cannot tell from that phrasing alone that both measurements apply to those planets.

When the connection is true, the researcher can add a sentence such as “We use transit photometry to study hot Jupiters.” Appending this form to the nine missed supported briefs recovered all nine names. This is an assisted retry using the known relationship. It does not measure independent comprehension. The app never adds that sentence on the researcher's behalf.

**Development history.** The first five pairs informed the rules. On the next four, `3ff355e` got one right and incorrectly assigned a previous group's radio timing to the project. After revision, `150b702` declined all four subsequent proposals, including the correct ones. We then added explicit future-tense and purpose-first constructions. The final five pairs were written independently after the naming rules at `208ba8b` were frozen. The small sets test specific weaknesses and give no estimate of general accuracy.

The optional local model was asked to write names directly using the same requests. Its responses often repeated the acronym or ran words together. None survived the phrase and spelling checks, so these responses tell us little about scientific judgment. This differs from the [experiments asking for terms](TRIALS.md#asking-the-model-about-the-science). No model was trained or selected.

## Replay without weights

From the repository root, run the following with Python 3.10 or newer. To check the original rules against the same data, extract `git archive a5f23ce src` into a temporary directory and point `PYTHONPATH` at its `src` directory.

```sh
PYTHONPATH=src python - <<'PY'
from dataclasses import replace
import json
from pathlib import Path
from backronym import Request, generate

rows = json.loads(Path("examples/paired-locks.json").read_text(encoding="utf-8"))
for row in rows:
    req = Request(**row["request"])
    names = [c.phrase for c in generate(req).candidates]
    model = [c.phrase for c in generate(req, answers=row["reply"]).candidates]
    retry = []
    if row["supported"] and not names:
        method, subject = req.locks
        text = req.description + f" We use {method} to study {subject}."
        retry = [c.phrase for c in generate(replace(req, description=text)).candidates]
    print(req.target, row["supported"], names, model, retry)
PY
PYTHONPATH=src python -m unittest discover -s tests -p test_paired_locks.py
```

The [36 recorded requests](../examples/paired-locks.json) appear in order, in groups of five, four, four and five pairs. The test checks each prompt digest, both lock orders and three spelling limits. It also verifies that the wrong expansion would pass the mechanical checker. Pasted and directly generated names still require scientific review.

For a live repeat with the same [Qwen3-1.7B Q4_K_M file and runtime](TRIALS.md), use `backronym.models._chat_json(path, build_prompt(req), _RESPONSE_FORMAT, _RESPONSE_TOKENS, 0.4, seed=42)` for each request. These helpers are internal. The CPU run used four threads, a 4,096-token context and at most 896 output tokens. Each prompt requested up to two drafts for a one-name shortlist. Different runtimes can change the replies.

The safeguard applies to two separate locks with one recognized technique. Other locks still use the ordinary search. Even a direct phrase can be misleading in context. Test unfamiliar briefs again before expanding the rules or drawing conclusions about model quality.

## Answer one question without rewriting the brief

The default offline tool can ask which object your team studied with a particular technique. It leaves the field blank. Enter the object or class of objects as it appears in your description. If your team did not use that technique, edit the locks or the brief instead. The answer applies to that retry only. For instance, try this in an installed checkout.

```sh
brief="For the hot Jupiters in our sample, we combined transit photometry with radial velocities to work out the bulk densities."
backronym TPHJ "$brief" --lock 'Transit Photometry' --lock 'Hot Jupiters' --max-internal 0
backronym TPHJ "$brief" --lock 'Transit Photometry' --lock 'Hot Jupiters' --max-internal 0 \
  --observed-object 'hot Jupiters'
```

The first command asks “What did your team use Transit Photometry to study?” The second returns **Transit Photometry of Hot Jupiters**. In Python, check `result.clarification` and retry with `generate(dataclasses.replace(request, observed_object=answer))`. In JSON the question appears only when available. Both phrases must occur in the brief. The answer must give one whole locked subject. The tool also recognizes a limited set of measurements such as “bulk densities of hot Jupiters” and “knots in these protostellar jets”. It can accept counts, a determiner and a final period. It declines lists, comparisons and most full sentences. In the browser you can correct an unsuccessful answer in place. Editing the brief or the constraints clears it. Spelling limits, exclusions and locks still apply.

The app treats the reply as a statement by the researcher. It blocks some explicit rejections or exclusive assignments to another object, but cannot reliably detect every contradiction. Check the science. The answer field is unavailable for model calls and imported drafts. The assistant Skill checks spellings separately.

## Does the question help?

We added six new pairs to the original 18 and replayed the four approaches below. Each cell gives the number of supported names followed by the number of incorrect ones. Each pair permits one of each. Keep the original offline name if there is one. Otherwise, retry only when the app asks a question and there is a nonempty reply.

| Approach | Earlier 18 pairs | Six new pairs |
| --- | --- | --- |
| Offline, no follow-up | 9 / 0 | 1 / 0 |
| Simulated reply in the reader's own words | 17 / 0 | 5 / 0 |
| Simulated reply asking for just the object in the brief's wording | 18 / 0 | 6 / 0 |
| Local model answers the question, experimental | 12 / 2 | 3 / 0 |

Two separate AI assistants simulated readers. Each saw only shuffled fictional descriptions and method questions, without the target acronym, subject lock, other answers or expected labels. The first received a request to answer in as few accurate words as possible. The second was asked for just the object or class of objects using the wording in the brief and to leave the answer blank if the team did not use the technique. The first reader often included the quantity measured. The earlier exact check missed “knots in these protostellar jets”. The new check accepts it. Across these 24 pairs, the total went from 13 to 22 supported names with free replies and from 23 to 24 with short replies. These are development examples with simulated replies. How real researchers would respond remains open.

The small local model added five useful titles and two incorrect ones across the 24 pairs. It attributed X-ray imaging to pulsar wind nebulae instead of shell remnants and optical spectroscopy to carbon stars instead of white dwarfs. **The app does not let the model fill in a researcher's answer.** This experiment asks for objects. The earlier direct naming experiment asked for complete titles.

```sh
PYTHONPATH=src python tools/compare_clarifications.py
```

### Six further pairs with longer answers

A separate writer supplied six [additional pairs](../examples/long-replies.json). Another assistant saw shuffled descriptions and the method question, with no target or expected answer, and was asked to include both property and object. We kept the measurement rules unchanged after inspecting the replies.

| Approach | Supported names out of six | Incorrect pairings out of six |
| --- | ---: | ---: |
| No reply | 0 | 0 |
| Simulated longer reply with the old exact check | 0 | 0 |
| Same reply with the measurement check | 2 | 0 |
| Local model answers the question, experimental | 2 | 2 |

“The proper motions of nearby stars” gave **Differential Astrometry of Nearby Stars**. “How quickly millisecond pulsars spin down” was too indirect for the rules. The model chose red giants when the team observed subgiants and dwarf galaxies when the team observed massive spirals. Those errors explain why an answer field remains useful. None of these trials tested real users.

Run the command above for all three groups, including the group labeled `long`. To compare with the earlier exact check using the current replay script and recordings, run

```sh
before=$(mktemp -d)
git archive ea466ef src | tar -x -C "$before"
PYTHONPATH="$before/src" python tools/compare_clarifications.py
```

### Recording conditions

The [first recordings](../examples/clarifications.json) contain the six pairs following the initial 18 and three replies per brief, indexed by the SHA-256 digest of the exact local prompt. The script prints all accepted names, including errors. To repeat the inference, use the same Qwen file, runtime, threads and context as above. For each `req` from `cases` or `paired_cases`, call the following with the local file path. The model sees the description and method only.

```python
from backronym.models import _chat_json
from tools.compare_clarifications import prompt_for

schema = {"type": "json_object", "schema": {
    "type": "object", "properties": {"object": {"type": "string"}},
    "required": ["object"], "additionalProperties": False,
}}
prompt = prompt_for(req.description, req.locks[0])
response = _chat_json(path, prompt, schema, 64, 0.0, seed=42)
```
