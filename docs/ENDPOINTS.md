# Where people will use BACKRONYM

An astronomer should be able to ask “Can we call it FRIDAY?” in the tool they already have open. The shared promise is a shortlist that fits their brief, respects the phrases they want to keep or avoid, and shows exactly how each name spells the requested word.

## What stays the same

Every interface should accept the target, science brief, locked phrases, exclusions and limit on letters taken from inside words. Use the same spelling policy and show the contributing letters and internal-letter count. Let the researcher keep part of a result and try again. Allow an empty result when no suggestion passes.

The Python library is the reference for mechanical checks. Use it from the local app, CLI and public demo. Test any standalone checker against the same fixtures. The model or rules propose names. An astronomer still judges scientific accuracy and style. Different models can produce different names for the same request.

## Which model runs where

| Entry point | Who generates suggestions | Status |
| --- | --- | --- |
| Agent Skill for Codex or Claude Code | The model in the user's existing session | [Instructions in GitHub](../skills/backronym/SKILL.md). Public plugin packaging and discovery are planned. |
| Local browser app, CLI and Python library | Offline rules today. The intended model option is a compact astronomy model running on the user's device. | Working prototype from source. PyPI, model setup and hardware checks are pending. |
| Public web demo | Aim to use the same astronomy model on shared infrastructure. Show queues when capacity is exhausted. | Planned, subject to hosting eligibility, cost and privacy checks. No user API key required. |
| Optional [OpenRouter mode](HOSTED.md) in the installed app | A hosted model chosen and paid for by the user | Proposed. Preview and consent required for each request. |
| Hugging Face model download | The user runs the weights directly | Planned standard checkpoint and compact GGUF. Raw weights alone cannot enforce the application checks. |

The goal is one astronomy model family for the local and public apps, with a smaller file for personal computers. Test both versions on the same examples before release. A specialized model must improve the names enough to justify its download and latency. No model has been selected or trained yet. Keep the lightweight rules available offline.

The public project page and arXiv note should link to the demo, plugin installation, package, model files and source. GitHub remains the home of the code, example briefs, tests and documentation.

## First release candidate for AI assistants

Start with a Skill packaged for both hosts. It should work from a short brief or a manuscript the user already made available in the session. It uses the host's model and privacy settings. It needs no BACKRONYM weights, dedicated inference server or separate OpenRouter key.

1. Maintain one [Skill](../skills/backronym/SKILL.md) and package it with each host's required metadata. Test discovery from an ordinary naming request, explicit invocation and installation on a clean account.
2. Make checking automatic where possible. Today the Skill uses the local CLI when available and otherwise checks by hand. Make the difference visible. Test a bundled checker that needs no separate Python setup against the reference implementation, including impossible locks, hyphens, exclusions and skipped words.
3. Verify both hosts can install from a public source before relying on catalog approval. Document a direct installation path for each. Test updates and removal. Keep the simplest installation usable without entering an API key.
4. With owner approval, submit for discovery. Treat availability in search and a short install flow as release checks. Record the real listing links after they work from a new account.

### Distribution checks

- **Codex.** [OpenAI recommends plugins for installable Skills](https://developers.openai.com/codex/skills/). The [submission process](https://developers.openai.com/plugins/deploy/submission) supports a Skills-only package and requires publisher verification. Verify the actual Codex installation experience separately. A plugin that requires local execution has [desktop restrictions](https://developers.openai.com/plugins/deploy/desktop-only).
- **Claude Code.** [Anthropic supports a GitHub-hosted marketplace and a directory submission path](https://code.claude.com/docs/en/plugins/publish). The directory has account requirements and its Claude Code availability depends on account sync. It is distinct from the official Claude Code marketplace. Test both discovery and direct installation.
- **MCP.** A local server could expose the checker to several assistants. The simplest Skill works without one. Decide whether a server is essential before the first submission. OpenAI currently does not support adding an MCP server to an existing Skills-only plugin. A separate integration may be appropriate later.

Recheck platform rules before submitting. Nothing has been submitted or published to a plugin catalog.
