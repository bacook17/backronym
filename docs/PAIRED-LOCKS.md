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
