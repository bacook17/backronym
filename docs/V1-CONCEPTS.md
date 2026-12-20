# Testing explicit concept expansion in V1

This development experiment asks whether an astronomer gets a better shortlist if the writer receives a separate list of scientifically supported terms. The first comparison keeps the hosted V1 instructions and spelling rules at [b256946](https://github.com/bacook17/backronym/commit/b256946df8d6946d69fa53cf2064d79ab742fa40). The [delivery plan](DELIVERY-PLAN.md) describes how to choose the next version.

## Decision for the shared workflow

Use `staged` for new-name comparisons. In the matched development comparison it met the preselected five-percentage-point tolerance for finding a suggestion both blinded AI readers would show. The one-shot, two-pass and full workflows finished close together. The result supports the preference for a complete pipeline in a practical tie. It establishes neither a quality gain from the extra calls nor how astronomers will rate the names. Compact suggestions were uncommon and some reviewer decisions disagreed with both readers.

Keep the six steps in order. Specify the project, expand scientific vocabulary, generate names, validate the spelling and remove duplicates, evaluate eligible names, then rank them. A name can skip content words at every spelling setting. Stop after validation if no name qualifies. Keep `direct` and `expanded` for comparisons. The [opt-in command](HOSTED.md#preview-the-full-creation-workflow) and [browser on this branch](../web/README.md#use-your-openrouter-account) can use up to three separately approved requests.

## What reaches the writer

| Variant | Vocabulary | Generation | Scientific evaluation |
| --- | --- | --- | --- |
| `direct` | The writer considers equivalent expressions internally | Current V1 hosted prompt | Writer rates its own drafts |
| `expanded` | A fresh session returns a list of terms from the brief | Same prompt plus the list and a reminder to check it | Writer rates its own drafts |
| `staged` | Identical list to `expanded` | A separate writer produces only names | After local validation, a fresh session rates eligible names against the original brief |

The explicit vocabulary session sees just the brief. It can suggest new wording and grammatical forms. The brief remains the authority on the science. Each writer sees the same acronym, brief and internal-letter allowance. Each can return up to five titles. The ordinary V1 checker validates spelling, removes duplicates and applies [the same ranking formula](SCORING.md). In the [original trial](https://github.com/bacook17/backronym/tree/d33fc7f447e00a87a423d4d8791fd1d8604431ac) the zero setting required every content word to contribute its initial.

### Checking the intended spelling rule

In this follow-up, “initials only” specifies the source of selected letters. Extra content words can be skipped. For ordinary creation, each costs five alignment points at every letter budget. The browser and Python use the same rule. The original prompts for positive or unlimited budgets stay unchanged. The new zero prompt describes the extra-word rule. Test that setting with new drafts in every variant and report it separately from the original comparison. On other budgets the spelling score can be replayed on the saved drafts.

For example, **T**racking **I**nfrared **D**ust **E**mission in Nearby **S**upernovae spells TIDES. Skipping “in” costs nothing. Skipping “Nearby” gives a spelling score of 83 instead of 100. With the highest possible writing grade the combined score is 93. A name that leaves out a useful scientific detail can lose more than seven points on precision alone. The phrase-constrained and existing-name workflows keep their earlier rules.

The comparison of `expanded` with `direct` targets the added vocabulary step. Comparing `staged` with `expanded` changes both the writing task and the evaluator. That comparison cannot tell us how much each change contributed separately.

## Run the stages in Python

The installed [pipeline](../src/backronym/pipeline.py) accepts a callback for each model task. Use a fresh context per task. Pass only the supplied messages and output schema. Return a decoded JSON object. The callback can route tasks to different models. The package performs validation and ranking without consulting a model. An error ends the attempt.

```python
from backronym import Request
from backronym.pipeline import STAGED, run

project = Request("FRIDAY", "Fit radio interferometer data in Python using autodiff.")
# Fixed replies demonstrate the flow without a network request.
def respond(task):
    if task["stage"] == "expand":
        return {"terms": ["radio interferometric data", "autodiff"]}
    if task["stage"] == "generate":
        return {"names": ["Fitting Radio Interferometric Data with Autodiff in Python"]}
    return {"reviews": [{"id": 0, "faithful": True, "precision": 4, "clarity": 4,
                         "flair": 1, "reason": "Names the method and the data."}]}

print(run(project, variant=STAGED, respond=respond)["suggestions"])
```

### Optional OpenRouter provider

`backronym.hosted.run_pipeline(project, model=model_id, variant=STAGED, confirm=confirm)` uses the caller’s existing OpenRouter account. Supply a supported model ID and a confirmation function taking the stage name and exact request body. Review each body privately. Return the Boolean `True` only for the request a user has authorized. Each approved stage sends its own request and may incur a charge. The original single-request command remains available. The stage runner accepts a new project, its target and its spelling limit. Prior names and phrase constraints stay in the existing single-request workflow.

With `STAGED`, the first request sends the brief alone. The second includes it with the target, spelling settings and terms. The third includes it with numbered valid names when any survive. A cancellation, later size limit or malformed reply can stop an attempt after earlier charges. The runner never retries. To test a provider integration privately, use the simulated responses in [the tests](../tests/test_pipeline.py).

## Replay a project without an account

Run from the repository root with the package installed. The [trial tool](../tools/concept_trial.py) takes one JSON record on standard input. It prints either a prompt and its reply schema or a completed result. It never sends a request, loads a model, records a file or retries a failure.

```sh
python -m tools.concept_trial <<'JSON'
{"request":{"target":"FRIDAY","description":"Fit radio interferometer data in Python using automatic differentiation.","max_internal":1},"variant":"staged","replies":[]}
JSON
```

Append each decoded model reply to `replies` and run again. Only the returned messages and schema go to the next session. Keep the record containing previous replies private. The following are synthetic inputs for checking that the stages connect.

```json
[
  {"terms":["automatic differentiation","autodiff","radio interferometric data","fit"]},
  {"names":["Fitting Radio Interferometric Data with Autodiff in Python","Incorrect initials"]},
  {"reviews":[{"id":0,"faithful":true,"precision":4,"clarity":4,"flair":1,"reason":"Names the method and radio data."}]}
]
```

Only the first name spells FRIDAY. The evaluator receives that name with ID 0 and the original brief. It cannot replace the title or assign its rating to a different ID. When no valid drafts survive, the tool stops before evaluation. The completed result includes the original returned count, passes, distinct names, ranked names, number shown and the marked shortlist. The `valid` list is for blind evaluation and can include names the scientific reviewer rejected.

For `direct`, supply the normal V1 reply containing `question` and `reviews`. For `expanded`, put the vocabulary reply before that V1 reply. Use one first attempt per request. Record empty, interrupted and malformed replies separately. Retain them in the request denominator. The tool has no access to model histories or credentials and cannot verify how a reply was obtained.

## How to compare suggestions

1. Fix projects, budgets, conditions and judging criteria before reading outcomes. Reserve separate cases for final testing.
2. Use fresh sessions for each variant. Retain the original input, reply and stage order. For each project, verify that both expanded writers received exactly the saved terms and that the staged reviewer received only valid drafts and the description.
3. Pool identical wording within each project and shuffle independently for two new readers. Hide variant, rating, order and whether a draft was displayed. Ask whether the reader would show that exact suggestion to an astronomer. Allow modest imprecision and omissions. Record material changes to science, awkward wording and loss of specificity.
4. Count a successful request only when both readers accept the same displayed name. Report paired gains and losses, the first choice, short names, spelling rejections, scientific objections and empty results. Treat the eight-word check as a diagnostic. Split hyphenated parts as the spelling checker does.
5. Keep experimental assistant results separate from live provider measurements, installed Skill checks and human feedback. The cost of each additional provider call matters.

Run the local tests with `python -m unittest discover -s tests -p test_concept_trial.py -v`. These verify the prompts, data passed between stages, rating IDs and scoring with fixed replies. Only real generation and a separate reading can address name quality.
