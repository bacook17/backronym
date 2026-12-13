# BACKRONYM for AI assistants

Choose a word and describe your astronomy project. BACKRONYM asks your current assistant to propose expansions, keep required phrases, exclude unwanted terms and highlight the letters that spell the word.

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

> Use BACKRONYM to name a project called MIST. We use infrared images of interstellar clouds to map the temperatures of silicate grains. Keep “Silicate Temperatures” together and use initials only.

You can then ask for a different emphasis or keep a phrase from one of the answers. Check each suggestion against the real science.

Already have a name? Ask for a critique.

> Use BACKRONYM to score and improve LENS, “Learning to Estimate Noisy Shapes.” We train a neural network to estimate galaxy ellipticities from noisy shapes for weak lensing. Keep LENS and use initials only.

The original names the noisy input as the quantity being estimated. An example revision is

> **L**earning **E**llipticities from **N**oisy **S**hapes · **94/100**
> This puts the quantity you estimate first and still names the input.

Expect one ranked list with a score and a short reason for each suggestion. The score combines spelling with the assistant’s assessment of the wording and fit to the project.

The Skill works with the model and permissions of your existing session. There is no BACKRONYM account, API key or separate model download. Your assistant's normal usage charges and data handling still apply. Avoid providing confidential project details to an online assistant without permission.

The included checker uses Python 3.10 or newer and the standard library. When local execution is available it checks the target, spelling budget and phrase constraints. It needs no package installation. Without those tools, the assistant can check by hand and give qualitative feedback only.

The packaged Skill includes the MIT license in `LICENSE`.
