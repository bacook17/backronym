# BACKRONYM

**B**uilding **A**cronyms from **C**ontext and **K**eywords  
**R**everse **O**ptimization of **N**ames for **Y**ou and **M**e

Choose a word and describe an astronomy project. BACKRONYM suggests names, checks the spelling and highlights the letters it used. For example, a Python package for fitting radio interferometry data with automatic differentiation could become **FRIDAY**.

> **F**itting **R**adio **I**nterferometric **D**ata with **A**utodiff in P**y**thon

## Where to start

| What you want to do | How to do it |
| --- | --- |
| Find a name in Codex or Claude Code | [Install the Skill](docs/SKILL.md). Your assistant prepares vocabulary, drafts names and evaluates the ones that pass the checker. |
| Use a model through your own OpenRouter account | Try the [command line](#use-your-own-openrouter-account) or run the [browser client](web/README.md). Live requests can cost money. |
| Try the spelling controls offline with no model | Run the [template demo](#try-it-locally). It uses a built-in astronomy vocabulary and can return an empty list. |
| Try local astronomy with a connected writer | The [V2 demo](docs/V2-DEMO.md) supports both Skills and a Python writing callback. The trained weights are private. |
| Run every stage offline | The [experimental local writer](docs/V2-DEMO.md#fully-offline-experiment) needs the private model files. Expect more empty results. |

**Which workflow has been tested?** The [six-stage V1 workflow](docs/V1-CONCEPTS.md) tied one-shot generation in practical terms on 360 projects. In the [1,000-project comparison](docs/V2-STAGES.md), two AI readers liked a displayed name on 895 projects with Codex throughout and 819 with local astronomy and Codex writing. Many names ran long. The fully local writer still struggles to fit the science and the letters together.

[Project history and handoff](docs/HANDOFF.md) · [Interfaces and availability](docs/ENDPOINTS.md) · [Development checklist](docs/ROADMAP.md) · [Original plan](docs/PLAN.md) · [Original ACRONYM paper](https://arxiv.org/abs/1903.12180)

## Use an existing AI assistant

[Install the local Skill for Claude Code or Codex](docs/SKILL.md). For a new name your assistant prepares scientific vocabulary, drafts titles and evaluates the names that pass the spelling check. See [the workflow and its controls](docs/V1-CONCEPTS.md). The bundled checker uses Python 3.10+ without a separate package install. Public catalog listings are pending.

Already have a name? [Score it and ask for revisions](docs/SCORING.md). Try “Score and improve LENS, Learning to Estimate Noisy Shapes. We infer galaxy ellipticities from noisy shapes. Use initials only.” The checker measures spelling. The assistant critiques the science and wording.

## Use your own OpenRouter account

Run the [browser client](web/README.md) or try this command after installing the Python package. The preview is free and needs no credentials.

```sh
backronym TIDES 'Track infrared emission from dust in nearby supernovae.' \
  --openrouter openai/gpt-5.4-mini --staged --preview
```

The preview shows what the model gets for vocabulary. The writer uses that vocabulary to draft names. After a local spelling check, a fresh request reviews the distinct matches. The [full workflow](docs/HOSTED.md#preview-the-full-creation-workflow) uses **up to three paid requests**. You approve each one separately. For a live attempt, set `OPENROUTER_API_KEY` locally, remove `--preview`, and follow the prompts. Only share briefs you can send to OpenRouter and the provider.

Without `--staged`, the command keeps its single request. Use that mode to [score or revise an existing name](docs/HOSTED.md#generate-or-revise). The browser uses your own OpenRouter login and follows the full workflow for ordinary new names.

## Try it locally

The original offline demo uses templates. With Python 3.10 or newer, build a single file for its CLI and web app from the checkout.

![Offline interface showing highlighted FRIDAY suggestions](docs/images/local-example.png)

```sh
python tools/build_app.py dist/backronym.pyz
python -ISB dist/backronym.pyz web
```

Copy `dist/backronym.pyz` to another folder or machine and run it with Python 3.10+. The archive includes the offline generator and web assets, with no pip installation required. Pass `--help` to see the CLI options. Choose a new output path when rebuilding.

For the `backronym` command and Python imports, install the package in a virtual environment.

```sh
python -m pip install .
backronym web
```

The app opens a local browser tab at `http://127.0.0.1:7860/`. Try the radio example, then change the spelling limit to initials only. The Y in Python is internal, so that expansion disappears. Use `--no-browser` to print the URL without opening it or `--port 0` to choose a free port. Press Ctrl+C to stop the server.

To reuse part of a name, highlight whole words in a suggestion and choose **Keep selection**. Click **Generate names** to apply your edits. Each kept phrase has a remove button. You can also type phrases into the form, separated by commas.

The offline generator needs no account, network service or model download. The `-ISB` command above isolates the portable app from installed packages. For optional GGUF inference, use the installed `backronym` command with `llama-cpp-python` and a local model file. The [Linux CPU guide](docs/V2-OFFLINE.md) explains how to prepare the files on one machine and install them offline on another.

## Command line

```sh
backronym FRIDAY 'A Python package that fits radio interferometric visibilities using automatic differentiation.' \
  --lock 'Radio Interferometric Data' --ban Fast --max-internal 1

backronym FRIDAY 'A search for faint rings in disks around young stellar objects' --max-internal 0

backronym BEAR 'A tool for retrieving exoplanet atmospheres from transmission spectra using Bayesian inference' --json
```

Pass `--file abstract.txt` instead of a description, or use `-` to read from standard input. Input is UTF-8 text. For the reserved word `web`, use `backronym generate WEB 'your brief'`. Run `backronym --help` to see all options.

- **Lock a phrase** with `--lock`. Repeat the option for more than one. Each phrase must occur as consecutive whole words, ignoring case and whitespace. Use `--ban` to exclude terms.
- **Clarify an observation** when the offline tool asks what your team studied with a locked technique. Answer with just the object name from the brief. In the terminal repeat the command with `--observed-object 'hot Jupiters'`, for example. The [paired examples](docs/PAIRED-LOCKS.md) explain what the tool checks.
- **Set the spelling limit** with `--max-internal 0` for initials only, a positive number for an internal-letter budget, or `any` to remove the limit. The default is one. The first letter comes from the start of the first word. For new names the Skill, hosted workflow and [V2 writer](docs/V2-CREATION.md) allow extra content words with a penalty, even at zero. Common connectors can be skipped for free. The original offline commands, phrase constraints and name reviews still require every content initial at zero.
- **Check model output** with `--prompt` to export instructions and `--answers names.json` to validate a reply such as `{"candidates":["Faint Ring Identification in Disks Around YSOs"]}`. These are separate commands using the same brief. No external API is called. Share only material you intend to give another service. See the [baseline examples](docs/BASELINE.md) and [Agent Skill](skills/backronym/SKILL.md).
- **Use an existing local GGUF** with `python -m pip install '.[local]'`, then `backronym web --model /path/to/chat-model.gguf`. The optional runtime may require native build tools. Use a trusted chat model with a compatible template and JSON output. Models are supplied by the user.
- **Try extracting science terms locally** with `backronym web --terms-model /path/to/chat-model.gguf`. The same option works on the command line, or call `generate(request, terms_model_path="/path/to/chat-model.gguf")`. Python assembles and checks the names. In [24 examples](docs/TRIALS.md#asking-the-model-about-the-science) the offline rules alone produced the same shortlists with less computation. This option is experimental.

## Python

```python
from backronym import Request, generate

brief = Request(
    target="FRIDAY",
    description="A search for faint rings in disks around young stellar objects",
    max_internal=0,
)
result = generate(brief)
for name in result.candidates:
    print(name.phrase, name.positions)
if not result.candidates:
    print(result.message)
```

Each candidate carries zero-based character offsets into its original phrase and an internal-letter count. The same validation runs for local drafts, GGUF responses and imported suggestions. A valid spelling guarantees neither scientific accuracy nor good prose.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

Tests run without external network access or trained weights. Tests of the optional inference runtime use a stand-in. For the optional UI check, install Playwright and Chromium in a development environment and run `python tools/check_ui.py`. See how we [prepare licensed astronomy text](docs/CORPUS.md) and [test the trained reviewer](docs/V2-ASTRONOMY.md).

Keep unpublished drafts, corpus exports, credentials, and weights outside tracked files. The [plan](docs/PLAN.md) records the intended product and costs at planning time. Follow the [checklist](docs/ROADMAP.md) for current scope.

## License

BACKRONYM’s original software, including the website, Python tools, assistant Skills and accompanying documentation, is available under the [MIT License](LICENSE). Keep the copyright and license notice with copies or substantial portions of the software.

Astronomy source material, third-party dependencies and model weights have their own terms. See the [corpus guide](docs/CORPUS.md) for the source and attribution records. This repository does not distribute the astronomy snapshot or a trained model.
