# BACKRONYM for AI assistants

Choose an acronym and describe your astronomy project in a sentence or paste an abstract. Try this in Codex or Claude Code.

> Use BACKRONYM to suggest names for MAP. We measure how fast asteroids rotate. Use initials only.

The shortlist might include this name.

> **M**easuring **A**steroid **P**eriods · **94/100**

Your assistant drafts up to six names in one batch and judges their scientific fit, clarity and flair. A local Python checker verifies the spelling, removes duplicates and ranks the results. Each score combines spelling (40%) and the assistant's judgment (60%). Check the science yourself. A batch can yield a short list or no qualifying names.

By default, one letter can come from inside a word. You can choose initials only, allow up to 16 internal letters or leave the number unlimited. Extra words are allowed even with initials only. Skipping a content word costs points.

## Install from a local build

Open the folder containing `.agents`, `.claude-plugin` and `plugins` in your terminal. Use the commands for your assistant.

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

Keep the folder in place and start a fresh session. To invoke the Skill explicitly, start your chat message with `$backronym:backronym` in Codex or `/backronym:backronym` in Claude Code.

The checker needs local execution and Python 3.10 or newer with the standard library. The Skill uses your existing session. It needs no BACKRONYM account, API key or separate model download. Your assistant's usual charges and data handling apply. Share confidential details only with permission.

## Legacy requests

You can still explicitly request a spelling check, a critique or revision of an existing name, or required and excluded phrases. With phrase constraints, initials-only spelling uses every content word's initial.

> Use BACKRONYM to score and improve LENS, “Learning to Estimate Noisy Shapes.” We train a neural network to estimate galaxy ellipticities from noisy shapes for weak lensing. Keep LENS and use initials only.

The packaged Skill includes the MIT license in `LICENSE`.
