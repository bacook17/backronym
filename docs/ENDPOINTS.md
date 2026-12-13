# Where people will use BACKRONYM

An astronomer should be able to ask “Can we call it FRIDAY?” in the tool they already have open. The shared promise is a shortlist that fits their brief, respects the phrases they want to keep or avoid, and shows exactly how each name spells the requested word.

## What stays the same

Every interface should accept the target, science brief, locked phrases, exclusions and limit on letters taken from inside words. Use the same spelling policy and show the contributing letters and internal-letter count. Let the researcher keep part of a result and try again. Allow an empty result when no suggestion passes.

The Python library is the reference for mechanical checks. Use it from the local app, CLI and public demo. Test any standalone checker against the same fixtures. The model or rules propose names. An astronomer still judges scientific accuracy and style. Different models can produce different names for the same request.

## Three interfaces, two model options

BACKRONYM should offer a compact astronomy model if it earns its place, or a hosted model paid for by the user. The [Hugging Face Hub](https://huggingface.co/docs/hub/en/models-the-hub) distributes weights. It does not automatically run inference. The public demo needs separate compute.

| User interface | Open weights | Frontier model |
| --- | --- | --- |
| Claude Code and Codex Skills | Call the local Python package with the astronomy model installed. | By default, ask the assistant already in the session. Optionally call the package with a user-selected OpenRouter model. |
| Python package, CLI and local browser app | Download from the Hub once and work disconnected. | The [Python and CLI OpenRouter mode](HOSTED.md) requires explicit consent. The loopback app stays offline. |
| Public web page | Try the astronomy model in a shared, quota-limited Hugging Face Space if eligible. | The [private preview](../web/README.md) connects to OpenRouter with the visitor’s own account. |

The assistant's own model is an additional execution path. It lets the Skill work without installing weights or entering a second API key. Calling the local package requires tool access and explicit setup. A local model call from a hosted assistant does not make the conversation private. Use the standalone offline app for confidential work.

**Available today.** The Python package runs from source with offline rules, imported replies and experimental local GGUF support. The [locally installable Skill](SKILL.md) uses the host model and includes the same Python spelling checks. The Python package, CLI and separate web preview support OpenRouter. A specialized model, managed downloads, public demo and plugin catalog listing are pending. The offline rules also provide a useful control for assessing the model.

**Distribution.** Aim for one astronomy model family, with a standard checkpoint and a compact GGUF edition for personal computers. Test both versions on the same examples. Raw weights alone cannot enforce the application's checks. The project page and arXiv note should link to the demo, plugin installation, package, weights and source as they become available.

## How the free demo would work

A visitor chooses a word and enters a short public description. The page clearly states that the text goes to Hugging Face. A Gradio Space validates the brief and queues one batch of model suggestions. [ZeroGPU](https://huggingface.co/docs/hub/en/spaces-zerogpu) lends a GPU for the model call and releases it afterwards. The same Python code used on laptops checks spelling and phrases. Reuse the session's drafts for filtering when possible. A different model download on the user's computer is unnecessary.

Hugging Face currently lists up to two free ZeroGPU Spaces for a personal account in good standing with verified email and age over 30 days. The published daily allowance is two GPU minutes for anonymous visitors or five for signed-in free users, shared across ZeroGPU Spaces. Account eligibility, wait times and requests per minute of GPU time need checking before launch. Quotas apply to GPU use, not time spent reading results.

Use the visitor's own quota. BACKRONYM should provide no shared billing key or automatic paid fallback. Warn visitors before sending a request that Hugging Face can automatically draw on a PRO, Team or Enterprise user's prepaid credits once their included GPU time runs out. When capacity runs out, show the queue or quota message, examples and local setup instructions. Keep a user's choice of backend explicit, including any switch to OpenRouter.

### What would justify putting the demo online

The [first 24 projects](TRIALS.md#asking-the-model-about-the-science) gave identical shortlists with the new local model option and with the revised rules alone. There is no demonstrated benefit from that model on those requests. The spelling checker is useful even when name generation falls short.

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
