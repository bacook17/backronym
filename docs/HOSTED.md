# Optional hosted suggestions through OpenRouter

BACKRONYM starts in offline mode. A user could opt in to a hosted model by supplying an OpenRouter API key for their own account and selecting a model. OpenRouter bills that account under its current pricing and limits. This is a design proposal.

## Preview and consent

The app builds the exact prompt with the existing naming prompt builder. Before every send, show the complete prompt, selected model, provider routing settings, and output token limit. Call out that the prompt includes the target, project description, kept phrases, and excluded terms. The user can edit or cancel, or choose **Send to OpenRouter** to approve one request. The server binds that approval to the exact preview and invalidates it after use or whenever the request changes. The CLI shows the same preview and requires interactive confirmation.

## Installed app and Python package

- Read `OPENROUTER_API_KEY` from the local process environment. Keep it server-side and use it only for the authorization header. Keep credentials out of browser data, command arguments, logs, and error messages.
- Send the approved request from the local process to the allowlisted HTTPS endpoint `https://openrouter.ai/api/v1/chat/completions`. Use a fixed API URL, reject redirects, and keep the browser connected to the loopback app. Retain its existing Host and Origin checks.
- Require a user-selected model. Disclose provider routing and any available data controls in the preview. Disable provider fallback and automatic retries. Cap input and output size, set a timeout, and show authentication, rate-limit, and billing errors.
- Treat the reply as proposed expansions. Parse it and apply the same local spelling, phrase, and ranking rules used for offline suggestions. Clearly label hosted results. The researcher still checks whether each name fits the science.

## Possible public website connection

The website has no access to the visitor's environment variables. Keep its authorization flow separate from the installed app. Prefer **Connect OpenRouter** over a form that asks people to paste a permanent key into a shared demo.

[OpenRouter OAuth with PKCE](https://openrouter.ai/docs/use-cases/oauth-pkce) supports authorization against the visitor's credits. The visitor signs in on OpenRouter, chooses the key's spending limit and expiration, and returns to an HTTPS callback. OpenRouter issues an API key to the app. This still gives the page access to a spending credential. The limits are editable by the visitor, and the provider defaults can be unlimited.

- Use a separate static page with no third-party scripts. Generate a fresh verifier and random `state` for each sign-in and use the S256 challenge. Preserve only that temporary pair across navigation, for example in session storage. Verify the returned state on a dedicated callback before exchanging the code. Clear both values after the attempt, remove callback parameters promptly and keep them out of logs.
- Exchange the code directly from the browser and keep the resulting API key in memory only. Never persist the key in browser storage. Keep it away from the Space, BACKRONYM servers, logs and analytics. Disconnect clears memory. Show how to revoke the key at OpenRouter.
- Send only a confirmed prompt directly to OpenRouter. Apply the same local checks to the response in the browser. Confirm browser access, callback handling, limits, privacy and checker parity before launch. If this cannot be done safely, keep hosted access in the installed app.

This flow is a proposal. No account was connected and no calls were made to hosted inference.

## Confidential drafts

Hosted models may offer a wider pool of drafts or recognize unfamiliar terminology. A request also sends its full previewed prompt off the machine. OpenRouter and the upstream provider process the text under their applicable data and retention policies. For unpublished manuscripts, embargoed observations, or proposals, use the offline generator or local GGUF when sharing is restricted. If sharing is permitted, preview an approved summary that omits identifying or sensitive details.

## Proposed CLI

With the key available to the local process, the user selects the model by identifier. This example uses a placeholder identifier.

```sh
backronym FRIDAY 'Fit radio interferometric visibilities with automatic differentiation.' \
  --openrouter-model vendor/model
```
