# Try the BACKRONYM Skill locally

Use the assistant you already have in Codex or Claude Code. The default workflow needs no BACKRONYM account, API key or model download. Your host's usual charges and privacy settings still apply. A local checker cannot make a conversation with a hosted model private.

## Install from a checkout

These steps create a local plugin catalog for both hosts. It contains one Skill, its README and the shared Python spelling checker. There are no hooks, MCP servers or automatic network calls by the checker. You can inspect the generated files before installing. Nothing is published to a directory.

From the repository root in a POSIX shell, use Python 3.10 or newer.

```sh
python3 tools/build_skill.py dist/assistant
```

The builder prints the absolute path. Keep the output directory in place while you use the plugin. It must be a new directory to avoid overwriting existing files. No pip installation is necessary for the default workflow.

### Codex

```sh
codex plugin marketplace add "$PWD/dist/assistant"
codex plugin add backronym@backronym-local
```

### Claude Code

```sh
claude plugin marketplace add "$PWD/dist/assistant"
claude plugin install backronym@backronym-local
```

Start a fresh session in your chosen host. The Skill appears as `backronym:backronym`.
For a permitted local session without plugin installation, point the assistant
to `dist/assistant/plugins/backronym/skills/backronym/SKILL.md` in the build.
Keep the adjacent `scripts/check` directory with it. The instructions alone
cannot verify a name.

## Creating a new name

For standard naming, the [Skill](../skills/backronym/SKILL.md) uses the [same creation stages](V1-CONCEPTS.md) as Python. The assistant prepares up to 24 scientific terms from the brief. It then uses that list and the brief to draft up to five names. Local code checks the spelling and removes duplicates. The assistant assesses only the surviving names against the brief. The checker ranks them using 40% spelling and 60% name quality. If no drafts pass, the workflow ends without an assessment or a second batch.

The assistant keeps the brief outside the checker. The local JSON includes vocabulary, drafts and model assessments as they become available. Treat these as private project data too. The checker never contacts a model. Fresh contexts depend on host permissions and capabilities. A same-conversation review has seen the earlier work.

The plugin bundles no model or inference runtime. You can opt into [local astronomy](#optional-local-astronomy) for a new name if you already have the private adapter.

## Try it

In a fresh chat, start the request with the full command for your host.
Type it in the assistant chat, outside your terminal shell.

| Host | Explicit command |
| --- | --- |
| Codex | `$backronym:backronym` |
| Claude Code | `/backronym:backronym` |

Follow the command with a space and your brief. For example, try this request.

> I'd like to call a project TIDES. We track infrared emission from dust in nearby supernovae. Please use initials only.

One possible answer is **T**racking **I**nfrared **D**ust **E**mission from
**S**upernovae. Adding *Nearby* before *Supernovae* can lower the score
without breaking the spelling. The assistant needs local execution and
Python 3.10 or newer to verify the names. The checker receives no project
description.

### Optional local astronomy

For a new name, you can ask either host to use the [private V2 demo](V2-DEMO.md).
A local Qwen3 model with the astronomy adapter supplies the vocabulary and
assesses the valid drafts. **Your connected assistant still writes the names.**
It sees the brief, the vocabulary and tool output. Its usual charges and
data handling apply. Use only a brief you may share with that host.

Install the Skill as above. Separately, follow the demo setup for the
matching BACKRONYM package with the `local-v2` extra. Keep the trusted
`base.gguf` and `astro.gguf` files in a verified folder outside the plugin
and repository. Check the setup using your own absolute paths.

```sh
"/path/to/venv/bin/python" -IB -m backronym.astronomy --bundle "/path/to/bundle" --check
```

Use the Python interpreter from that installation. The helper needs access
to installed packages, so omit the bundled checker's `-S` flag. After the
full Skill command for your host, try the following with those same paths.

> Use local astronomy with Python `/path/to/venv/bin/python` and bundle `/path/to/bundle`. Find a name for TIDES. We track infrared emission from dust in nearby supernovae. Use initials only.

The assistant gives the local helper the actual brief through standard input.
It uses the returned vocabulary in order, including repetitions, with the
original brief to draft up to five names once. Python checks spelling and
removes duplicates. If any names qualify, the local model assesses them
against the original brief. The same ranking rule applies. An empty list
ends the attempt. On error the assistant reports the failed step and stops
without switching models or trying again.

Keep the helper's temporary JSON private and remove it after use. Keep
manuscripts and credentials out of it. The ordinary `scripts/check`
command still rejects records containing a project description. Reviews
and phrase constraints remain separate from this option.

### Reviews and phrase constraints

Requests to improve an existing name or honor required or excluded phrases
follow a separate workflow. For initials only, every content word must
contribute its initial.

> Use BACKRONYM to suggest a name for FRIDAY. This Python package fits radio interferometric visibilities using automatic differentiation. Keep “Radio Interferometric Data”, exclude “Fast” and allow one internal letter. Tell me how you checked it.

Then ask for initials only. “Fitting Radio Interferometric Data with Autodiff in Python” uses the second letter of Python and should disappear. An empty result is appropriate if the assistant cannot find a valid alternative.

The assistant proposes and edits the names. When shell access and Python 3.10+ are available, it can check the spelling and constraints by running the bundled checker. Otherwise the Skill asks the model to label manual checks. Neither check establishes scientific accuracy.

### Try an ambiguous observation

> Find a name for USBS using initials only. Keep “Ultraviolet Spectroscopy” and “Blue Stragglers”. We studied blue stragglers and horizontal branch stars using ultraviolet spectroscopy and optical photometry.

The Skill should ask “What did your team use ultraviolet spectroscopy to study?” Try answering “horizontal branch stars”. The assistant should withhold **Ultraviolet Spectroscopy of Blue Stragglers** even though it spells USBS. With a JSON-only request, expect an empty candidate list if the connection is unresolved.

### Test the checker directly

The checker accepts one UTF-8 JSON object on standard input. A nonzero exit
signals invalid input. To start ordinary creation, supply an empty list of
replies.

```sh
python3 -ISB dist/assistant/plugins/backronym/skills/backronym/scripts/check <<'JSON'
{"target":"TIDES","max_internal":0,"replies":[]}
JSON
```

The checker returns an `expand` task. At each step the assistant adds the
brief to the task's `fields` as `description` in memory, follows the supplied
instructions and schema, appends the decoded response to `replies` and runs
the checker again. The next tasks are `generate` and, if any names qualify,
`evaluate`. At `done`, the checker returns counts and ranked suggestions.
For an example with fixed replies, see the [packaged Skill tests](../tests/test_skill.py).

For a spelling check, send raw `candidates` and any constraints.

```sh
python3 -ISB dist/assistant/plugins/backronym/skills/backronym/scripts/check <<'JSON'
{"target":"DUST","max_internal":0,"locks":["Spectral Templates"],"candidates":["Deblending Using Spectral Templates","Deblending Using Spectral Templates Today"]}
JSON
```

Only `[D]eblending [U]sing [S]pectral [T]emplates` qualifies. The second title has an extra content word. The flags isolate Python from the surrounding environment, skip site packages and suppress bytecode writes.

### Replay a saved V2 batch

The checker still accepts up to six previously rated `proposals`. The
[earlier assistant comparison](V2-CREATION.md#match-a-saved-assistant-batch)
limited each writer to three drafts. Send `proposals` separately from
`replies`. This input uses a precision rating of zero to exclude a name.
Staged creation uses a separate `faithful` judgment, so a generic but
accurate name with zero precision can still qualify.

```sh
python3 -ISB dist/assistant/plugins/backronym/skills/backronym/scripts/check <<'JSON'
{"target":"MAP","max_internal":0,"proposals":[{"phrase":"Measuring Asteroid Periods","precision":4,"clarity":4,"flair":1}]}
JSON
```

This example scores 94 out of 100. The current creation checker charges
five alignment points per skipped content word. The earlier V2 checker
charged 30, so scores and ordering can change. For historical scores, use
the [earlier checker](https://github.com/bacook17/backronym/tree/83fd826deb5a177cc855d40823b4ea02de1950c9).

## Remove or update

Run both removal commands for the host you installed. To replace the Skill, build into a new directory, add that directory as the marketplace, and reinstall the plugin using the steps above. This also picks up changed instructions when the plugin version stays the same. Start a fresh session to load the replacement.

```sh
codex plugin remove backronym@backronym-local
codex plugin marketplace remove backronym-local
```

```sh
claude plugin uninstall backronym@backronym-local
claude plugin marketplace remove backronym-local
```

## Verification and release status

On Linux we used temporary profiles with Codex CLI 0.172.0-alpha.2 and Claude Code 2.1.346. Both loaded the Skill from the local catalog and removed it successfully. The checker inside each installed copy accepted 19 of [49 draft names](../tests/fixtures/skill_checks.json) across ten requests, exactly matching the expected results. Claude Code's strict local validation passed. These checks exercised installation, discovery and verification. They did not run a paid assistant session or measure how often a model chooses the Skill on its own.

Both hosts also picked up changed instructions after reinstalling a fresh build at `0.1.0-dev.0` and after upgrading to `0.1.0-dev.1`. Claude Code kept old files in its cache and loaded the correct replacement after reinstalling.

A separate V1 replay used `examples/review.json` with the checker from each installed copy. All six copies across the two hosts and three installation rounds left the misleading original unranked and returned 94 and 76 for the alternatives. These tests exercised the local tooling without logging into a provider. The following check goes one step further by invoking the installed Skill in each host.

For a new build, run both checks below from the repository root. The first validates the plugin locally. The second also checks selected public directory requirements. Neither submits the plugin.

```sh
claude plugin validate --strict dist/assistant/plugins/backronym
claude plugin validate --strict --profile directory dist/assistant/plugins/backronym
```

### Verify explicit activation without a model

On 13 December 2026 we ran both installed CLIs above in fresh Linux profiles.
The full commands loaded the complete Skill instructions in the first request.
Plain prompts and the shorter Codex spelling `$backronym` made the description
available but did not load the instructions in that request.

On 20 December 2026 both CLIs passed the explicit activation check with
`0.1.0-dev.3` in fresh Linux profiles. The installed checker in each
profile also replayed the staged TIDES example with fixed replies.

To reproduce this from the checkout, use a Linux machine with user and network
namespaces enabled, `unshare`, `ip`, Python 3.10+ and the desired CLI on PATH.
Run the corresponding line below. Each creates a temporary network with only
the loopback interface. Skip the test if namespaces are unavailable.

```sh
unshare --user --map-root-user --net sh -ec 'ip link set dev lo up && python3 -ISB tools/check_skill_hosts.py codex'
unshare --user --map-root-user --net sh -ec 'ip link set dev lo up && python3 -ISB tools/check_skill_hosts.py claude'
```

[The test](../tools/check_skill_hosts.py) installs and removes the plugin in
a disposable profile. It runs the checker directly from each host's installed
copy with fixed replies for all three TIDES tasks. It checks that the writer
gets the complete term list, that only one distinct spelling reaches review
and that the final score is 94.

A local server checks instruction loading in both hosts and returns scripted
replies. In Codex it also directs the CLI to run a saved MAP `proposals` batch
and two legacy reviews. With [the saved LENS ratings](../examples/review.json)
the original stayed unscored and the alternatives scored 94 and 76. Requiring
“Noisy Shapes” excluded the 76-point alternative containing “Noisy Sources”.
These checks use no local model or live provider. They do not test autonomous
checker use, automatic Skill selection or the quality of generated names.

### Could the checker work without a Python installation?

A private Linux x86-64 experiment bundled CPython 3.12.14 with the unchanged checker. We traced the standard library files loaded by the DUST example above, copied 53 modules and the interpreter into a local runtime, and ran its Python with `-ISB` against the staged `scripts/check` directory. The compressed archive was about 11.3 MiB, or 30.7 MiB unpacked.

We moved the directory to a new path containing spaces and ran the bundled checker with only an empty `PATH` in the environment. Its output, errors and exit status matched the reference for all 49 draft names, 14 invalid inputs and three additional checks covering Unicode, a byte order mark and an empty list. The checker also ran when launching system Python and opening network sockets were blocked. It still had read access to the host filesystem.

We installed a local test copy with the runtime under `scripts/native/linux-x86_64` on both hosts. Both preserved executable permissions. Running each installed launcher directly with an empty `PATH` accepted exactly the expected 19 of 49 drafts. We could not confirm automatic assistant invocation. The Codex offline session timed out and Claude Code's validator failed to start on both the modified and original plugin in that environment.

**The plugin built by this repository still requires Python for automatic verification.** Before distributing a runtime, review licenses, security updates and signing, and test complete installations on machines without Python across operating systems.

### Public distribution

Public listing needs separate approval. The build includes the website’s planet mark as a square 512-pixel plugin icon. Both plugin manifests declare MIT and the plugin includes the full license. Claude Code 2.1.346 passed local strict validation and its directory profile on 13 December 2026. The directory performs additional safety and policy reviews at submission. Public installation, automatic activation and public upgrades still need testing. See the [distribution plan](ENDPOINTS.md).
