# BACKRONYM for AI assistants

Choose a word and describe your astronomy project. Your assistant prepares a list of useful scientific terms, drafts names and assesses the ones that spell the word. A local checker uses the letters and those assessments to rank the suggestions.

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

Keep the folder in place. Start a fresh session and try asking the following.

> Use BACKRONYM for TIDES. We track infrared emission from dust in nearby supernovae. Use initials only.

Initials only means every selected letter is an initial. Extra words are fine. Review each suggestion against the science. Existing-name reviews and requests with required or excluded phrases use a separate workflow that requires every content initial at zero.

Already have a name? Ask for a critique.

> Use BACKRONYM to score and improve LENS, “Learning to Estimate Noisy Shapes.” We train a neural network to estimate galaxy ellipticities from noisy shapes for weak lensing. Keep LENS and use initials only.

The original names the noisy input as the quantity being estimated. An example revision is

> **L**earning **E**llipticities from **N**oisy **S**hapes · **94/100**
> This puts the quantity you estimate first and still names the input.

Expect one ranked list with a score and a short reason for each suggestion. The score combines spelling with the assistant’s assessment of the wording and fit to the project.

The Skill works with the model and permissions of your existing session. There is no BACKRONYM account, API key or separate model download. Your assistant's normal usage charges and data handling still apply. Avoid providing confidential project details to an online assistant without permission.

The included checker uses Python 3.10 or newer and the standard library. When local execution is available it checks the target, spelling budget and phrase constraints. The checker uses local JSON containing terms, drafts and assessments. Keep those data private. It needs no package installation. Without those tools, the assistant can check by hand and give qualitative feedback only.

The packaged Skill includes the MIT license in `LICENSE`.
