# BACKRONYM browser client

Serve only [public](public) at the root of a dedicated origin. The page is completely static. To try it on your machine, run this from the repository root and open http://localhost:3333/.

```sh
python -m http.server 3333 --bind 127.0.0.1 --directory web/public
```

Use the two links above the form on mobile or desktop. The highlighted link marks the current page. Select **Generate names** and choose a recorded example, or enter an acronym and brief. **Score & improve** has its own form and requires the existing expansion. Clicking the review action on a selected draft transfers the brief and constraints. Open **Advanced options** for required phrases, exclusions and the letter budget.

## One request on your account

1. Connect OpenRouter in a regular top-level browser tab. Approve the key in the new tab. Review the spending limit and expiration on OpenRouter. The suggested $1 limit and one hour are editable.
2. Return to the original tab. Choose a model and inspect the request. Only **Send to OpenRouter** sends project text. OpenRouter and its selected provider receive the prompt and may charge your account. Do not share confidential material without permission.
3. Inspect the model’s explanations and the locally highlighted letters. A model can be wrong about the science. Editing constraints reruns the local checks without another call.
4. **OpenRouter connected** opens the disconnect control. Disconnecting or reloading forgets the key in this tab. Revoke the key separately in [OpenRouter settings](https://openrouter.ai/settings/keys).

## Hosting and maintenance

Include the MIT notice in `public/LICENSE.txt` with any copy of the website. Use HTTPS outside localhost, with no third-party scripts. Preserve the same origin for the app and `/connect/`. The latter must serve its own index, including when OpenRouter adds query parameters. Disable query logging on this path where possible. Keep the original tab open during authorization. If the second tab is blocked or the original tab cannot receive the code, close the dialog and reconnect in the same browser profile. If a send fails, check OpenRouter activity before trying again.

The price shown before sending is a dated reference. OpenRouter determines
the actual charge. Before deployment, match each model ID in `router.js`
to the [public catalog](https://openrouter.ai/api/v1/models). Multiply
`pricing.prompt` and `pricing.completion` by one million to get the input
and output rates shown in the app. Update `ratesDate` alongside `rates`.
Check that the model still supports structured outputs and token limits.
The browser tests check the display with simulated replies and never
fetch live prices.

The spelling logic in `align.js` mirrors Python. Check both versions on the saved examples after changing the rules. See [the integration notes](../docs/HOSTED.md).

## Test without an OpenRouter account

Node 22+ and jsdom are development dependencies only. From the repository root, run the following commands. The Ubuntu Python 3.12 job uses the same commands with Node 24 before running the Python and browser comparison.

```sh
npm ci --prefix web/tests --ignore-scripts --no-audit --no-fund
node web/tests/router.cjs
```

The tests substitute an in-memory transport and run the callback and main page scripts with separate DOMs. They cover the two forms, example replay, state validation, challenge verification, duplicate sends, cancellation, errors, revisions and disconnect. No provider credentials or paid service are needed.

### Desktop and mobile browser check

Run the following from the repository root in a development environment. If
Chromium is already on your PATH as `chromium`, skip the browser download.

```sh
python -m pip install playwright
python -m playwright install chromium
python web/tests/check_layout.py
```

This check serves the static files in memory and intercepts every page request.
Headless Chromium tests the two page links, example selection, simulated
sign-in and callback, cancellation, generation, revision with preserved
constraints, disconnect and horizontal overflow at 1400, 390 and 320 pixels.
It requires no account, key or web server. Live provider behavior and physical
phone browsers still need separate testing.

## When an attempt goes wrong

Check **Last request details** to tell a provider failure from an empty response, incomplete review, spelling or phrase failure, repeat or scientific judgment. The counts describe the original attempt. Changing constraints locally does not overwrite them. The report lives in the current tab and disappears on reload. A failure in the send dialog also offers **Copy diagnostics**.

**Report a problem** opens a preview. Adding the summary is optional and off by default. Opening the draft sends the preview to GitHub. The visitor still needs to choose whether to submit a public issue. Do not paste a private brief, model reply, API key or authorization link. The report includes only fixed status fields, model, timing, numerical usage and counts.

The browser shows up to five matching suggestions in one list. Each scored suggestion combines wording and project fit (60%) with spelling (40%). Select a name for its short explanation. Older recorded examples with no model assessment show spelling only. Broad descriptions can still fit, while invented claims and incomplete assessments stay out of suggestions. When nothing fits, the page can ask one question or offer a free spelling recheck. Another generation requires a new confirmation.

### More options

Select a returned OpenRouter suggestion and choose **More options**. The
preview shows the chosen title first, followed by other eligible suggestions.
The model can take inspiration from the first title. The brief remains the
authority on science. Confirming sends one more billable request including up
to ten earlier names. No wording is locked automatically. Use **Keep phrases**
for a phrase that must stay exactly as written.

The app filters repeated titles without regard to case or spacing. Earlier
eligible titles in that request remain available under **Earlier suggestions**
even if no new option qualifies. Changing the project, entering a different
original, starting an ordinary generation request successfully or reloading
clears that history. The two pages keep separate state. The diagnostics
contain counts only for earlier and repeated names.
