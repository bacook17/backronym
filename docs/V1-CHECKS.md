# V1 verification

**20 December 2026 · private development build.** The [verified software](https://github.com/bacook17/backronym/commit/514a798c7e4c9e0b87fb7c56279f19e4695c8c11) is ready for [account testing](#remaining-verification).
The hosted website is unchanged. Nothing has been submitted to a package or plugin directory.

## Six-stage creation

- **Browser.** We opened the extracted static site on localhost, loaded a recorded example and switched between the two pages at widths of 1400, 390 and 320 pixels in Chromium. Sign-in, separate approvals, interrupted requests and disconnect used simulated responses. The separate offline app also passed its checks at these widths.
- **Replay.** On 1,000 saved reference cases and eight demo cases, the browser matched installed Python on 2,974 request previews and the resulting marked names, scores and order. Fifty attempts stopped after drafting because there was nothing to review. This checked the handling of saved replies. No live model received a brief.
- **Python.** Two builds produced identical wheels. A clean Linux installation upgraded from `0.1.0.dev2` to `0.1.0.dev3`. Staged creation, single-request creation, follow-up and existing-name previews matched the portable app, including after uninstall and reinstall. A noninteractive staged request without a key was refused.
- **Skills.** We installed and removed the previous and new catalogs in disposable profiles using Codex CLI 0.172.0-alpha.2 and Claude Code 2.1.346. Each loaded `0.1.0-dev.3` by [explicit invocation](SKILL.md#try-it) with a simulated provider. Each installed checker gave the same fixed TIDES example 94/100. A plain request advertised the Skill in the test without loading it. Automatic selection by a live model remains unverified.

The [separate V2 installation check](V2-OFFLINE.md#installation-check-on-20-december-2026) used the actual private model files.

## What works

These earlier checks from 13 December cover the single-request workflow.

| Area | Evidence | Limit |
| --- | --- | --- |
| Name generation and review | The [Python and browser request builders](HOSTED.md) produced byte-identical previews in 12 comparisons covering four model IDs. Both require explicit consent. | A matching request cannot guarantee a good model response. |
| Spelling, scoring and revision | The library, hosted Python replay, packaged Skill and website agreed on 51 suggestions and one original across 11 cases. The [draft counts](HOSTED.md#how-many-drafts-survived) show 21 suggestions passed the spelling and phrase rules. The misleading original remained unscored. | These fixtures include deliberate failures and supplied ratings. They cannot predict a model’s success rate. |
| Browser | Both workflows passed in Chromium at 1400, 390 and 320 pixels. Tests cover switching pages, retaining phrases, reviewing a request, selecting a result and disconnecting. | Simulated provider responses and phone viewports. No physical phone verification. |
| Local installation | A clean Linux environment upgraded from `0.1.0.dev0` to `0.1.0.dev1` without a forced reinstall. The installed command and standalone archive produced identical previews before and after removal and reinstallation. | These were local wheels. A public package index was never used. |
| Assistant plugins | [Isolated Codex and Claude Code installations](SKILL.md#verify-explicit-activation-without-a-model) passed discovery, explicit activation, upgrades, checker replay and removal. | Scripted replies verified loading. Automatic selection by a live model is untested. |
| Short briefs | [Two assistant trials](HOSTED-EXAMPLES.md) covered four invented projects, including a wrong measurement that still spelled the word. | No paid calls. The brief about exoplanet timing is fictional. |

## Reproduce the checks

In a development environment, install the checkout and follow the [website
test setup](../web/README.md) for Node, jsdom and Playwright. Use `npm ci`
as described there to install jsdom under `web/tests`. Without jsdom the
Python suite skips its browser comparison.

At [2efdc55](https://github.com/bacook17/backronym/commit/2efdc55b4e9e710c9d1f67540060d2defd3f7389) the [checks](https://github.com/bacook17/backronym/actions/runs/49134040701) included 223 Python tests and 16 browser tests on Ubuntu with Python 3.12. Two of the browser cases cover repeated originals and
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

### Verify a private upgrade

Upgrade the previous V2 build at `4ba88aa` from `0.1.0.dev2` to
`0.1.0.dev3`. Compare the follow-up request after the upgrade, from
the standalone archive and after a clean install. The
[optional local astronomy setup](SKILL.md#optional-local-astronomy)
is separate from this default installation check.

An earlier issue illustrates why the versions matter. The last build
before More options (`b52a53f`) and the first combined preview both used
`0.1.0.dev1`. pip could skip the upgrade and leave the installed command
without `--previous`.

Use a POSIX shell at the repository root with Git history including
`4ba88aa`, Python 3.10+, a recent pip (tested with 26.2.2) and setuptools
77.0.3 or newer. The commands use only local files.

```sh
work=$(mktemp -d)
(
set -eu
test -d "$work"
unset PYTHONPATH OPENROUTER_API_KEY
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
echo "$work"
mkdir "$work/previous"
git archive 4ba88aa1e39a31ae24953d4cc0f8a7ae2d587663 | tar -x -C "$work/previous"
python3 -m pip wheel --no-deps --no-build-isolation "$work/previous" -w "$work/wheels"
python3 -m pip wheel --no-deps --no-build-isolation . -w "$work/wheels"
python3 tools/build_app.py "$work/backronym.pyz"
cd "$work"
python3 -m venv --without-pip test-env
test_backronym_pip() { python3 -Im pip --python test-env/bin/python "$@"; }
preview_backronym_map() {
  "$@" MAP "Measure asteroid rotation periods." --max-internal 0 \
    --previous "Measuring Asteroid Periods" --openrouter openai/gpt-5.4-mini --preview
}
test_backronym_pip install --no-index wheels/backronym-0.1.0.dev2-*.whl
test_backronym_pip install --no-index --upgrade wheels/backronym-0.1.0.dev3-*.whl
test-env/bin/python -c 'from importlib.metadata import version; assert version("backronym")=="0.1.0.dev3"'
preview_backronym_map test-env/bin/backronym > installed.json
preview_backronym_map python3 -ISB backronym.pyz > standalone.json
cmp installed.json standalone.json
test_backronym_pip uninstall -y backronym
test ! -e test-env/bin/backronym
test-env/bin/python -c 'from importlib.util import find_spec; assert find_spec("backronym") is None'
test_backronym_pip install --no-index wheels/backronym-0.1.0.dev3-*.whl
preview_backronym_map test-env/bin/backronym > clean.json
cmp installed.json clean.json
)
```

The temporary directory printed by the script holds the builds and test
environment. For the assistant upgrade, build the old and new catalogs
from the checkout root in the same shell.

```sh
python3 "$work/previous/tools/build_skill.py" "$work/old-catalog"
python3 tools/build_skill.py "$work/new-catalog"
```

Use [the local installation and removal steps](SKILL.md) in disposable
profiles. Install the old catalog, remove it, then install the new one
and remove it. Check for `0.1.0-dev.2` and then `0.1.0-dev.3`.
In the earlier V1 check, both Codex and Claude Code loaded `0.1.0-dev.0` and then
`0.1.0-dev.1`. All four installed checkers returned an unscored LENS
original and scores of 94 and 76 for the alternatives in
[the saved review](../examples/review.json). Both hosts stopped listing
the plugin on removal.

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
   or missing results. Open this build using [the local browser instructions](../web/README.md).
   On **Generate names**, clear the form and try TIDES with “We track infrared
   emission from dust in nearby supernovae.” Keep both phrase fields blank.
   Confirm the model and cost limit. Inspect terms, drafting and review
   requests before approving each send. With successful replies the app stops
   at two requests if no title passes spelling. Otherwise it asks for a third.
   Disconnect and check actual charges
   in OpenRouter. Revoke the test key separately. Record the model ID,
   counts and whether you would use the best name. Keep login links,
   keys, project text and server logs private. A physical phone check is pending.
2. **Real assistant sessions.** In each host, try a fresh brief. Verify Skill
   selection, vocabulary reaching the writer, checker execution and the
   highlighted letters. Record explicit invocation and automatic selection
   separately.
3. **Distribution.** MIT covers the software and Skills. The local Claude Code
   directory checks passed. Confirm public listing requirements and obtain
   release approval from Ben. Keep artifacts private until approved.
