# Create a name with a local astronomy model

An astronomer wants **MAP** for a code that measures how fast asteroids rotate.
One possible name is **M**easuring **A**steroid **P**eriods. The tool should show a
shortlist of names with the contributing letters highlighted and one score per
name. A good demo can have fewer than five answers. If none qualify, it says so.

## How the models work together

| Stage | Responsibility |
| --- | --- |
| Specification | Read the acronym, brief or abstract and maximum number of internal letters. |
| Concept expansion (optional) | Suggest relevant astronomy vocabulary. The original brief remains the authority. |
| Generation | Draft one batch of short project names. |
| Validation | Check the exact spelling, count internal letters and remove repeats in Python. |
| Evaluation | Compare each surviving name to the original brief for scientific fit, clarity and flair. |
| Ranking | Combine spelling (40%) and name quality (60%) and show the best suggestions. |

These stages describe responsibilities. V1 can combine drafting and review
in one frontier request. In the V2a experiment a local astronomy adapter
handles optional vocabulary and evaluation. A frontier model drafts the names.
V2b will replace just the drafting step with a separate local adapter trained
to write project names. The public V1 site and Skill are unchanged.

Extra words are allowed in this creation workflow, even at zero internal
letters. Skipping a content word lowers the spelling score. Skipping a
connector like *of* is free. The first letter must come from the first
word's initial. Hyphens start new words. V1's earlier strict mode keeps
its original behavior for existing callers.

There is no repair step or automatic second request. Leave phrase
requirements and exclusions for V3. Keep concept expansion off by default
until it consistently improves names. Work on editing existing names and
reusing vocabulary is outside this experiment.

## Try the hybrid command

Use Python 3.10 or newer and a local Qwen3 base GGUF with its matching
astronomy LoRA GGUF. Both files must already exist. This repository
provides the code only. The model uses local CPU inference.

```sh
python -m pip install '.[local]'
python -m backronym.creator MAP 'We measure asteroid rotation periods.' \
  --model /path/to/qwen3.gguf --astro /path/to/astronomy.gguf \
  --frontier openai/gpt-5.4-mini --max-internal 0
```

For this mode, set `OPENROUTER_API_KEY` privately in the environment.
Check the exact outbound request in an interactive terminal. Type `SEND` to approve that request once.
OpenRouter and the selected provider receive the brief, acronym, spelling
setting and any vocabulary hints. An approved call can incur charges.
Never send unpublished material without permission. The local reviewer
uses the original brief and valid names. Model scores are estimates and
can miss scientific mistakes.

Use `--max-internal any` for an unrestricted number of internal letters.
Add `--concepts` for optional vocabulary. Use `--json` to see the counts
for drafts returned, spelling passes, distinct valid names, ranked names
and names shown. A batch with three drafts, two duplicate valid names and
one miss has three returned, two passed and one distinct. Only that single
distinct name is evaluated.

## Verify the workflow without a key or weights

```sh
python -m unittest discover -s tests -p test_creation.py
```

The tests supply fake responses to exercise the real request preview,
approval, letter checks and ranking. They do not measure model quality.
Compare generated drafts and useful final names separately on the same
briefs when testing new models. Record attempts even when no name survives.
Keep model files, input data, credentials and private runs out of Git.
