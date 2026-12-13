# OpenRouter integration

## Browser client

The [standalone web client](../web/README.md) supports direct browser requests to a model the visitor chooses. This is separate from the installed Python app. The private preview uses the same client. No shared account is involved.

- Sign-in uses [OpenRouter OAuth with PKCE](https://openrouter.ai/docs/use-cases/oauth-pkce). The original tab keeps the random verifier and state in memory. A second tab returns to a dedicated callback, clears the URL query and sends the single-use code and state over a same-origin channel. The original tab validates state and exchanges the code directly with OpenRouter.
- The spending credential stays in memory. Users can change the suggested spending limit and expiry on OpenRouter. Refreshing the tab forgets the key but does not revoke it. The site host can receive the callback URL with a short-lived code. It does not need the verifier, API key or project text.
- Users choose a model and preview the exact request. The browser sends one confirmed request directly to OpenRouter. No retries, redirects or provider fallback are allowed. The provider must support the requested parameters and the data collection restriction. This setting does not guarantee confidentiality.
- The model proposes expansions and supplies judgments using a structured reply. The browser checks spelling and phrases, removes duplicates from the shortlist and combines spelling with ratings only for supported names. Users see up to five matching suggestions, each with one score and a short explanation when selected. A high score does not guarantee scientific correctness.

**Verification boundary.** The private preview was checked with simulated OAuth and completion responses. The owner tried an earlier version with OpenRouter. The latest prompt still needs a live test. No public rollout is implied.

## Installed app proposal

The following design applies to a future Python client. The current CLI and loopback web app remain offline.

## Preview and consent

The app builds the exact prompt with the existing naming prompt builder. Before every send, show the complete prompt, selected model, provider routing settings, and output token limit. Call out that the prompt includes the target, project description, kept phrases, and excluded terms. The user can edit or cancel, or choose **Send to OpenRouter** to approve one request. The server binds that approval to the exact preview and invalidates it after use or whenever the request changes. The CLI shows the same preview and requires interactive confirmation.

## Installed app and Python package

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

## Diagnostics before public release

The private preview is static. OpenRouter receives requests directly from the browser. The site cannot recover the text of an earlier attempt. The client exposes a temporary, inspectable summary and a visitor-initiated public issue draft. It does not post reports or store diagnostics on a project server.

For the final site, propose a small, separate diagnostic endpoint. Review the following before enabling it.

- Give visitors a clear privacy notice and control over reporting. Keep generation independent of diagnostic delivery. No extra paid model calls.
- Record the app revision, model, failure stage, status class, elapsed time and counts of returned, valid, distinct and ranked titles. Use a random per-attempt reference for support. Do not store project text, target, names, model output, error bodies, account identifiers, OAuth codes or keys.
- Reject unexpected fields and limit payload sizes and request rates. Check platform request logging, especially on the callback path. Restrict access, test automatic deletion and propose a seven-day retention window for owner review.
- Keep public GitHub reports separate from any private diagnostics. Require explicit review before attaching a summary. Test that crafted input and provider errors cannot enter shared fields.
