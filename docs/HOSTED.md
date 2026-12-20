# OpenRouter integration

## Browser client

The [standalone web client](../web/README.md) on this branch supports direct browser requests to a model the visitor chooses. It has its own static files and needs no installed Python package or shared account. The hosted preview may be older.

- Sign-in uses [OpenRouter OAuth with PKCE](https://openrouter.ai/docs/use-cases/oauth-pkce). The original tab keeps the random verifier and state in memory. A second tab returns to a dedicated callback, clears the URL query and sends the single-use code and state over a same-origin channel. The original tab validates state and exchanges the code directly with OpenRouter.
- The spending credential stays in memory. Users can change the suggested spending limit and expiry on OpenRouter. Refreshing the tab forgets the key but does not revoke it. The site host can receive the callback URL with a short-lived code. It does not need the verifier, API key or project text.
- New names use the [same three requests](#preview-the-full-creation-workflow) as staged Python creation. Each send requires approval of the exact request. Keep the selected model throughout the attempt. No retries, redirects or provider fallback are allowed. The provider must support the requested parameters and the data collection restriction. This setting does not guarantee confidentiality.
- The browser checks spelling and removes duplicates before sending eligible titles for review. The reviewer receives the original brief and numbered names. It cannot substitute a different title. No eligible names means no third charge. The browser combines spelling with the ratings, showing up to five matches with one score and a short explanation each. A high score does not guarantee scientific correctness.
- The request summary retains the original number of drafts, spelling failures and distinct names. The tab totals reported usage and labels partial or missing cost information. After you cancel, the provider may still charge for requests already sent. Verify in OpenRouter activity.
- Reviewing a name, using phrase constraints and requesting more options each retain one paid request. Manually copying a prompt to another assistant also uses the one-shot instructions.

**Verification boundary.** We tested the branch with simulated OAuth and completion responses. The owner tried an earlier version with OpenRouter. The new three-request flow still needs a live account test. No deployment or public rollout is implied.

## Python and command line

The CLI and Python library can generate names or review an existing expansion
with a model you choose. The default generator and `backronym web` stay offline.
The [separate browser client](../web/README.md) uses OpenRouter sign-in.
The Python path uses an environment variable and needs no additional packages.

### Preview the full creation workflow

```sh
backronym TIDES 'Track infrared emission from dust in nearby supernovae.' \
  --max-internal 0 --openrouter openai/gpt-5.4-mini --staged --preview
```

The first preview contains only the vocabulary request. The later requests depend on the model's answers. To run the [staged workflow](V1-CONCEPTS.md), set your own `OPENROUTER_API_KEY` and remove `--preview`. This can cost **up to three billable requests**. Each shows the exact outgoing JSON and waits for separate approval in a terminal. Type `SEND` for the first request. For each later request, type `SEND` followed by the four digits shown for that step. Stop before any step by pressing Enter. Earlier charges still apply.

1. The model gets the brief and suggests vocabulary.
2. The writer gets the brief, vocabulary, target and spelling limit. Python checks spelling and removes duplicates.
3. A fresh model request evaluates only the eligible titles and brief. If there are no eligible titles, no third call is made. The app ranks the assessed names locally.

Use `--staged` only for a new project. The existing single-request path below also supports previous names, phrase constraints and reviewing an original.

At each approval, check the selected model and output limit. Declining
the first prompt sends nothing. If an attempt stops after one or more
approvals, the terminal reports how many requests you approved.
OpenRouter activity is the source for actual charges. There
is no automatic retry. With `--json`, the previews and warnings still go
to the terminal and only the final result goes to standard output.

An empty shortlist can mean the writer supplied no names, every draft
missed the spelling limit or no name received a complete, favorable
assessment. The terminal tells you which happened. The first two
outcomes skip the review request. For the same information from JSON,
check `counts.returned`, then `counts.passed`, then `counts.ranked`.

### Try a free preview

For a new name, initials only means that every selected letter starts
a word. You can still skip words. Skipping a content word costs points,
while skipping a connector like *of* is free. The [Skill](SKILL.md) and
the browser on this branch use the same rule. Existing name reviews
and requests with required or excluded phrases retain strict initials.

```sh
backronym LENS 'Infer galaxy ellipticities from noisy shapes.' \
  --openrouter openai/gpt-5.4-mini --max-internal 0 --preview
```

The preview works without a key. It shows the exact JSON, including your brief,
target, phrases, any original name, model, provider settings and token limit.
Use `--file brief.txt` instead of the quoted description to keep it out of
shell history. Check the full request before sending. The selected model is
an example. The same four model IDs as the browser are available in
[`MODELS`](../src/backronym/_payload.py).

### Generate or revise

Set `OPENROUTER_API_KEY` in the calling process using a local secrets manager.
Keep it out of project files, command arguments and reports. Limit the key’s
credit on OpenRouter. Your account pays for each request. The price depends
on the model and token usage.

Remove `--preview` to see the request and confirmation prompt in a terminal.
Type `SEND` for one request. Press Enter to cancel. Piped approval is refused.
To critique a name and get alternatives with the same constraints, supply
`--original`. For example, this original mistakenly names the input as the
quantity being estimated.

```sh
backronym LENS 'Infer galaxy ellipticities from noisy shapes.' \
  --openrouter openai/gpt-5.4-mini --max-internal 0 --lock 'Noisy Shapes' \
  --original 'Learning to Estimate Noisy Shapes'
```

The original stays first. Suggestions get one score and one reason each.
Check the science yourself. When only the spelling limit blocks a suggestion,
the CLI offers a free local recheck. Type `YES` to accept or press Enter to
keep the original limit. If nothing fits, use the question to revise your brief. Another request requires fresh approval. Use `--json` to
keep the result on stdout and the confirmation on stderr.

### Python example

```python
from backronym import Request, hosted

project = Request("LENS", "Infer galaxy ellipticities from noisy shapes.", max_internal=0)

def approve(body):
    print(body)
    return input("Send one paid request to OpenRouter? Type SEND to approve. ") == "SEND"

print(hosted.preview(project, model="openai/gpt-5.4-mini"))
# When ready, call this in an interactive terminal.
# result = hosted.run(project, model="openai/gpt-5.4-mini", confirm=approve,
#                     original="Learning to Estimate Noisy Shapes")
```

The approval function receives the exact body. Only the Boolean value
`True` authorizes a send. Each call asks again. For a free offline recheck
of a saved model message, pass its decoded JSON object containing `reviews`
to `hosted.replay(project, reply)`. Keep the same brief and original.
For a spelling recheck during a call, `hosted.run` accepts an optional
`recheck` callback. It receives the proposed letter limit and must return
`True` to apply it to the same drafts without a second charge.
The local spelling and phrase rules may change without another call.
Discard old scientific judgments if the brief changes.

### How many drafts survived?

Python results and the hosted CLI's `--json` output include a `counts` object.
These five numbers follow the website's request summary. Ordinary terminal
output still shows one score and a reason for each eligible name.

| Stage | Field | What it counts |
| --- | --- | --- |
| Generation | `returned` | The writer’s full batch before filtering. In the single-request workflow, count the reviews array, including unreadable drafts. The separate assessment of your original is excluded. |
| Validation | `passed` | Drafts that spell the target and satisfy all phrase rules, including repeats. |
| Deduplication | `distinct` | Different passing names after ignoring case and normalizing spaces. |
| Scientific review and ranking | `ranked` | Distinct alternatives with a complete, favorable model assessment. A repeated original cannot count as an improvement. |
| Presentation | `shown` | Ranked names within the display limit. |

For example, with 10 returned and 6 passed, the rejection rate at validation
is 40%. With zero drafts the rate is undefined. Staged creation sends
only distinct spelling matches to a fresh review. In the single-request
path the model rates its own suggestions. Neither score establishes
scientific correctness.

In the single-request path, a free local spelling recheck keeps the original counts and reports the new
ones separately under `recheck_counts`. The two sets describe the same drafts.
The saved staged prompt still mentions that recheck because it shares
the comparison’s drafting instructions. The staged app drops spelling
misses before review. A new attempt requires new approvals.

The counts contain no project text. The rest of the result includes names
and explanations. Share only the counts if the project is private.

### Troubleshooting

Python sends one HTTPS POST per approved request to `https://openrouter.ai/api/v1/chat/completions`.
The key goes only in the authorization header. The client does not follow
redirects, retry, or allow provider fallback. It requests providers that
support the response format and decline data collection. Review the
provider’s privacy terms before sending unpublished work.

- For authentication or billing failures, check the local key and spending limit.
- If no provider can satisfy the settings, choose a different supported model.
- If a call times out or the reply is incomplete, check OpenRouter activity
  before trying again. An attempted request can still cost money.
- Input is limited to 32,000 UTF-8 bytes including instructions. Output is
  capped at 4,096 tokens with a 120-second socket timeout.

## Confidential drafts

Hosted models may offer a wider pool of drafts or recognize unfamiliar terminology. A request also sends its full previewed prompt off the machine. OpenRouter and the upstream provider process the text under their applicable data and retention policies. For unpublished manuscripts, embargoed observations, or proposals, use the offline generator or local GGUF when sharing is restricted. If sharing is permitted, preview an approved summary that omits identifying or sensitive details.

## Diagnostics before public release

The private preview is static. OpenRouter receives requests directly from the browser. The site cannot recover the text of an earlier attempt. The client exposes a temporary, inspectable summary and a visitor-initiated public issue draft. It does not post reports or store diagnostics on a project server.

For the final site, propose a small, separate diagnostic endpoint. Review the following before enabling it.

- Give visitors a clear privacy notice and control over reporting. Keep generation independent of diagnostic delivery. No extra paid model calls.
- Record the app revision, model, failure stage, status class, elapsed time and counts of returned, valid, distinct and ranked titles. Use a random per-attempt reference for support. Do not store project text, target, names, model output, error bodies, account identifiers, OAuth codes or keys.
- Reject unexpected fields and limit payload sizes and request rates. Check platform request logging, especially on the callback path. Restrict access, test automatic deletion and propose a seven-day retention window for owner review.
- Keep public GitHub reports separate from any private diagnostics. Require explicit review before attaching a summary. Test that crafted input and provider errors cannot enter shared fields.

## More options from a previous result

Supply up to ten earlier titles. Put the preferred title first. It guides
style and cannot introduce scientific facts. The prompt includes these names,
so review them before sending. The first-pass mechanical counts still include
repeated titles. Ranking excludes any exact repeat after normalizing spacing
and case. Near paraphrases can still appear.

```sh
backronym BEAM "We estimate asteroid masses with Bayesian inference." \
  --previous "Bayesian Estimates of Asteroid Masses" \
  --openrouter openai/gpt-5.4-mini --preview
```

Repeat `--previous` to avoid other titles. In Python pass the same list of
strings as `previous=` to `hosted.preview`, `hosted.run` and `hosted.replay`.
The browser populates this list when the user chooses **More options**.
