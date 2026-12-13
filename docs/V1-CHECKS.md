# V1 verification

On 13 December 2026 we first tested the software at [4f5ac01](https://github.com/bacook17/backronym/commit/4f5ac015d67fdc4d1f21359829585249e636266a).
We repeated the local checks at [1b39701](https://github.com/bacook17/backronym/commit/1b397017a4d90cdff34edb755920a720e46da421)
after improving the CLI confirmation and browser feedback on incomplete reviews.
The project is in private testing. No public release or trained model is implied.

## What works

| Area | Evidence | Limit |
| --- | --- | --- |
| Name generation and review | The [Python and browser request builders](HOSTED.md) produced byte-identical previews in 12 comparisons covering four model IDs. Both require explicit consent. | A matching request cannot guarantee a good model response. |
| Spelling, scoring and revision | The library, hosted Python replay, packaged Skill and website agreed on 51 suggestions and one original across 11 cases. The [draft counts](HOSTED.md#how-many-drafts-survived) show 21 suggestions passed the spelling and phrase rules. The misleading original remained unscored. | These fixtures include deliberate failures and supplied ratings. They cannot predict a model’s success rate. |
| Browser | Both workflows passed in Chromium at 1400, 390 and 320 pixels. Tests cover switching pages, retaining phrases, reviewing a request, selecting a result and disconnecting. | Simulated provider responses and phone viewports. No physical phone verification. |
| Local installation | A fresh Linux environment installed a wheel, upgraded from the older development build, removed it and reinstalled it. The standalone archive ran without installed dependencies. | Both wheels use the same development version, so the upgrade required a forced reinstall. |
| Assistant plugins | [Isolated Codex and Claude Code installations](SKILL.md#verify-explicit-activation-without-a-model) passed discovery, explicit activation, upgrades, checker replay and removal. | Scripted replies verified loading. Automatic selection by a live model is untested. |
| Short briefs | [Two assistant trials](HOSTED-EXAMPLES.md) covered four invented projects, including a wrong measurement that still spelled the word. | No paid calls. The brief about exoplanet timing is fictional. |

## Reproduce the checks

In a development environment, install the checkout and follow the [website
test setup](../web/README.md) for Node, jsdom and Playwright. Use `npm ci`
as described there to install jsdom under `web/tests`. Without jsdom the
Python suite skips its browser comparison. The repeat run passed 222 Python tests and
16 browser tests. Two of the browser cases cover repeated originals and
incomplete reviews. The latest CLI tests also check the summary and cost
warning beside the final confirmation.

```sh
python -m unittest discover -s tests
node web/tests/router.cjs
python web/tests/check_layout.py
python tools/check_ui.py
```

The first Chromium script intercepts all browser requests. The second uses
the offline app on a temporary loopback port. Neither calls a model.
For the packaging check, build into a fresh folder, then use a clean
virtual environment outside the source tree.

```sh
python -m pip wheel --no-deps . --wheel-dir dist/wheels
python tools/build_app.py dist/backronym.pyz
python tools/build_skill.py dist/assistant
python -ISB dist/backronym.pyz LENS 'Infer galaxy ellipticities from noisy shapes.' --openrouter openai/gpt-5.4-mini --preview
```

Install the wheel with `python -m pip install PATH_TO_WHEEL`. Check the
same preview with `backronym`, then uninstall with
`python -m pip uninstall backronym`. Confirm the command is gone before
reinstalling. Use the [Skill instructions](SKILL.md) in separate profiles.

## Two Skill examples to try in a fresh session

Two assistants explicitly read the packaged Skill and ran its bundled checker.
We replayed the saved checker inputs against the extracted test bundle.
The resulting scores depend on the supplied judgments. Use the examples to
check behavior, not to demand the same wording or score from another session.

> Suggest CRISP names for comparing rotation in stellar populations using
> spectra of stars in young clusters. Keep “stellar populations”, exclude
> “catalog” and use at most one internal letter.

The assistant chose **C**omparing **R**otation **i**n **S**tellar
**P**opulations (88/100). We then requested “young clusters” as an additional
required phrase and initials only. It retained the earlier constraints and
explained why the Y cannot fit CRISP. A subtitle was offered separately.

> Score and improve MARS, Measuring Asteroid Rotation from Shadows. We infer
> asteroid radii from shadow chord lengths during stellar occultations.
> Keep “Measuring Asteroid” and use initials only.

The assistant withheld an overall score for the wrong quantity. It suggested
**M**easuring **A**steroid **R**adii from **S**hadows (94/100). This minimal
edit keeps the phrase and fixes the measurement.

## Remaining verification

1. **Real account.** The owner tried an earlier version and reported weak
   or missing results. The revised prompt still needs an approved live test.
   Use a nonconfidential brief and check the selected model and cost before
   each send. Generate, choose one result, keep a phrase, request a revision
   and disconnect. Check the actual charge in OpenRouter. Record the public
   model ID, draft counts and the quality of the best title. Keep login URLs,
   tokens, unpublished text and private names out of the repository.
2. **Real assistant sessions.** In each host, try a fresh brief and a
   misleading name. Verify Skill selection, checker execution and retention
   of a locked phrase. A manual invocation and an automatically selected
   Skill are different observations.
3. **Distribution.** MIT covers the software and Skills. The local Claude Code
   directory checks passed. Confirm public listing requirements and obtain
   release approval from Ben. Keep artifacts private until approved.
