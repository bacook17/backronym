# Where people will use BACKRONYM

An astronomer should be able to ask “Can we call it FRIDAY?” in the tool they already have open. The goal is a short list of names that describe the project and show exactly how each one spells the requested word.

## What stays the same

The [shared creation workflow](V2-CREATION.md) starts with an acronym, a science brief and an internal-letter allowance. A model prepares scientific vocabulary from the brief. A writer gets the complete list alongside the original request. Code checks spelling and removes duplicates. A separate model task compares eligible names with the original science. Ranking combines spelling and name quality into one score. A request can end with no suggestions.

Extra words are allowed, even for initials only. The selected workflow always includes concept expansion. The default OpenRouter command, the current browser client and historical experiments can still use other workflows. Focus V2 on creating new names. Defer further work on required or excluded phrases, existing names and automatic repair.

The Python library is the reference for mechanical checks. The [OpenRouter browser client](HOSTED.md) runs its own checks in JavaScript. Test both against the same examples. An astronomer still judges scientific accuracy and style. Different models can produce different names for the same request.

## Three interfaces, two model options

This table describes the intended destinations. The [Hugging Face Hub](https://huggingface.co/docs/hub/en/models-the-hub) can distribute weights. Running a public demo also requires compute.

| User interface | Open weights | Frontier model |
| --- | --- | --- |
| Claude Code and Codex Skills | Call the local Python package with the astronomy model installed. | By default, ask the assistant already in the session. Optionally call the package with a user-selected OpenRouter model. |
| Python package, CLI and local browser app | Download from the Hub once and work disconnected. | The [Python and CLI OpenRouter mode](HOSTED.md) requires explicit consent. The loopback app stays offline. |
| Public web page | Try the astronomy model in a shared, quota-limited Hugging Face Space if eligible. | The [private preview](../web/README.md) connects to OpenRouter with the visitor’s own account. |

The assistant's own model is an additional execution path. It lets the Skill work without installing weights or entering a second API key. Calling the local package requires tool access and explicit setup. A local model call from a hosted assistant does not make the conversation private. Use the standalone offline app for confidential work.

**Available today.** The [locally installable Skill](SKILL.md) uses the host model. The Python package, CLI and separate web preview support OpenRouter. The original offline app runs with templates or a user-supplied model. Public listings, a shared demo and managed model downloads are pending.

**Private V2 experiments.** We trained two sets of weights that modify the same small Qwen3 base model. The writer learns from project names paired with acronyms. The reviewer learns astronomy language from paper abstracts. In the [offline experiment](V2-CREATION.md#run-entirely-offline) both roles run on the user's computer. In the hybrid experiment a hosted model writes the names and the local model reviews them. The project does not yet distribute either set of weights.

**Distribution plan.** Provide the trained adapters in standard PEFT format and a compact GGUF edition for personal computers. Test the installation and the complete workflow with the matching base model. The application supplies the spelling checks. Link to the demo, plugin installation, package, weights and source as they become available.

## How the free demo would work

A visitor chooses a word and enters a short public description. The page clearly states that the text goes to Hugging Face. A Gradio Space validates the brief and queues one batch of model suggestions. [ZeroGPU](https://huggingface.co/docs/hub/en/spaces-zerogpu) lends a GPU for the model call and releases it afterwards. The same Python code used on laptops checks spelling. Visitors would need no model download.

Before launch, verify current account eligibility and daily limits for both visitors and the host. Measure queue times and requests per minute of GPU time. Quotas can be shared across Spaces.

Use the visitor's own quota. BACKRONYM should provide no shared billing key or automatic paid fallback. Check the host's billing rules and warn visitors before a request could use prepaid credits. When capacity runs out, show the queue or quota message, examples and local setup instructions. Keep a user's choice of backend explicit, including any switch to OpenRouter.

### What would justify putting the demo online

The [six-stage comparison](V2-STAGES.md) found that the local writer often lost the science while meeting the spelling rule. Pairing local astronomy with a Codex writer worked much better but requires access to a hosted model. Try the Skill first. The [older offline results](V2-WIDE.md) used different models and omitted the separate vocabulary pass.

Before launch, try unfamiliar, feasible briefs and compare actual names side by side with the rules and a strong reference model. Read the results for plausible scientific claims, natural phrasing and genuinely different choices. Include a case where a method belongs to someone else's work. Avoid credit for mechanically valid titles that misstate the project. Measure time to the first useful suggestion and confirm quota behavior. If small models still disappoint, offer the assistant Skill first and keep the model demo experimental.

## First release candidate for AI assistants

Start with a Skill packaged for both hosts. It should work from a short brief or a manuscript the user already made available in the session. It uses the host's model and privacy settings. It needs no BACKRONYM weights, dedicated inference server or separate OpenRouter key.

1. Maintain one [Skill](../skills/backronym/SKILL.md) and package it with each host's required metadata. Test discovery from an ordinary naming request, explicit invocation and installation on a clean account.
2. Make checking automatic where possible. The local plugin now includes a checker for machines with Python 3.10+. The standalone Skill can use the CLI or label manual checks. Make the difference visible. Test a bundled checker that needs no separate Python setup against the reference implementation, including impossible locks, hyphens, exclusions and skipped words.
3. Verify both hosts can install from a public source before relying on catalog approval. Document a direct installation path for each. Test updates and removal. Keep the simplest installation usable without entering an API key.
4. With owner approval, submit for discovery. Treat availability in search and a short install flow as release checks. Record the real listing links after they work from a new account.

### Distribution checks

- **Codex.** [OpenAI recommends plugins for installable Skills](https://developers.openai.com/codex/skills/). The [submission process](https://developers.openai.com/plugins/deploy/submission) supports a Skills-only package and requires publisher verification. Verify the actual Codex installation experience separately. A plugin that requires local execution has [desktop restrictions](https://developers.openai.com/plugins/deploy/desktop-only).
- **Claude Code.** [Anthropic supports a GitHub-hosted marketplace and a directory submission path](https://code.claude.com/docs/en/plugins/publish). The directory has account requirements and its Claude Code availability depends on account sync. It is distinct from the official Claude Code marketplace. Test both discovery and direct installation.
- **MCP.** A local server could expose the checker to several assistants. The simplest Skill works without one. Decide whether a server is essential before the first submission. OpenAI currently does not support adding an MCP server to an existing Skills-only plugin. A separate integration may be appropriate later.

Recheck platform rules before submitting. Nothing has been submitted or published to a plugin catalog.
