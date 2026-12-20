# BACKRONYM for AI assistants

Choose a word and describe your astronomy project. By default your assistant prepares a list of useful scientific terms, drafts names and assesses the ones that spell the word. A local checker uses the letters and those assessments to rank the suggestions.

Install from a local build by opening the folder containing `.agents`, `.claude-plugin` and `plugins` in your terminal. Use the commands for your assistant.

**Codex**

```sh
codex plugin marketplace add "$PWD"
codex plugin add backronym@backronym-local
```

**Claude Code**

```sh
claude plugin marketplace add "$PWD"
claude plugin install backronym@backronym-local
```

Keep the folder in place and start a fresh session. To invoke the Skill explicitly, start your chat message with `$backronym:backronym` in Codex or `/backronym:backronym` in Claude Code. Try this request.

> Use BACKRONYM for TIDES. We track infrared emission from dust in nearby supernovae. Use initials only.

By default, one letter can come from inside a word. You can choose initials only, allow up to 16 internal letters or leave the number unlimited. For new names, extra words are fine even with initials only. Skipping a content word costs points. Existing-name reviews and requests with required or excluded phrases use a separate workflow that requires every content initial at zero.

Already have a name? Ask for a critique.

> Use BACKRONYM to score and improve LENS, “Learning to Estimate Noisy Shapes.” We train a neural network to estimate galaxy ellipticities from noisy shapes for weak lensing. Keep LENS and use initials only.

The original names the noisy input as the quantity being estimated. An example revision is

> **L**earning **E**llipticities from **N**oisy **S**hapes · **94/100**
> This puts the quantity you estimate first and still names the input.

Expect up to five suggestions with a score and a short reason for each. The score combines spelling (40%) with the assistant’s assessment of the wording and fit to the project (60%). Check the science before choosing a name.

The default Skill works with the model and permissions of your existing session. There is no BACKRONYM account, API key or separate model download. Your assistant's normal usage charges and data handling still apply. Avoid providing confidential project details to an online assistant without permission.

The included checker uses Python 3.10 or newer and the standard library. When local execution is available it checks the target, spelling budget and phrase constraints. The checker uses local JSON containing terms, drafts and assessments. Keep those data private. It needs no package installation. Without those tools, the assistant can check by hand and give qualitative feedback only.

## Optional local astronomy for new names

If you already have the private astronomy adapter, you can ask your assistant to use it for vocabulary and assessment. Your connected assistant still sees the brief and terms and writes the names. Host charges and data handling still apply. The local helper also receives the brief.

This option requires a separate BACKRONYM installation with the `local-v2` extra and a verified folder with `base.gguf` and `astro.gguf`. The plugin contains neither the models nor the runtime. After the usual Skill command, try the following with your own absolute paths.

> Use local astronomy with Python `/path/to/venv/bin/python` and bundle `/path/to/bundle`. Find a name for TIDES. We track infrared emission from dust in nearby supernovae. Use initials only.

The assistant stops if the helper fails. Reviews and phrase constraints use the default workflow.

The packaged Skill includes the MIT license in `LICENSE`.
