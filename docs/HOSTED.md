# Optional hosted suggestions through OpenRouter

BACKRONYM starts in offline mode. A user could opt in to a hosted model by supplying an OpenRouter API key for their own account and selecting a model. OpenRouter bills that account under its current pricing and limits. This is a design proposal.

## Preview and consent

The app builds the exact prompt with the existing naming prompt builder. Before every send, show the complete prompt, selected model, provider routing settings, and output token limit. Call out that the prompt includes the target, project description, kept phrases, and excluded terms. The user can edit or cancel, or choose **Send to OpenRouter** to approve one request. The server binds that approval to the exact preview and invalidates it after use or whenever the request changes. The CLI shows the same preview and requires interactive confirmation.

## Request handling

- Read `OPENROUTER_API_KEY` from the local process environment. Keep it server-side and use it only for the authorization header. Keep credentials out of browser data, command arguments, logs, and error messages.
- Send the approved request from the local process to the allowlisted HTTPS endpoint `https://openrouter.ai/api/v1/chat/completions`. Use a fixed API URL, reject redirects, and keep the browser connected to the loopback app. Retain its existing Host and Origin checks.
- Require a user-selected model. Disclose provider routing and any available data controls in the preview. Disable provider fallback and automatic retries. Cap input and output size, set a timeout, and show authentication, rate-limit, and billing errors.
- Treat the reply as proposed expansions. Parse it and apply the same local spelling, phrase, and ranking rules used for offline suggestions. Clearly label hosted results. The researcher still checks whether each name fits the science.

## Confidential drafts

Hosted models may offer a wider pool of drafts or recognize unfamiliar terminology. A request also sends its full previewed prompt off the machine. OpenRouter and the upstream provider process the text under their applicable data and retention policies. For unpublished manuscripts, embargoed observations, or proposals, use the offline generator or local GGUF when sharing is restricted. If sharing is permitted, preview an approved summary that omits identifying or sensitive details.

## Proposed CLI

With the key available to the local process, the user selects the model by identifier. This example uses a placeholder identifier.

```sh
backronym FRIDAY 'Fit radio interferometric visibilities with automatic differentiation.' \
  --openrouter-model vendor/model
```
