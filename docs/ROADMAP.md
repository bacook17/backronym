# BACKRONYM development checklist

The [original product plan](PLAN.md) is a snapshot of the agreed scope. Update this file when a change lands. Keep each follow-up small enough to review and test on its own.

## Current priorities

- [x] V1 starts with [assistant-led naming and revision](SCORING.md) using the shared checker. Keep the old generator as a control for tests.
- [ ] Track mechanical acceptance, duplicate drafts and shortlist limits separately. Evaluate scientific usefulness on new projects with and without required phrases.
- [ ] Bring the same workflow to the Python package and local web app, then a visitor-funded website. Review [authorization and cost controls](HOSTED.md) before enabling any service.
- [ ] V2 separates adapting to astronomy language from learning to propose and edit names. Compare each against the same frontier examples before committing to any architecture.

## First offline prototype

- [x] Python library, CLI and loopback web UI with examples.
- [x] Word and phrase locks, excluded terms, selectable spelling limits and deterministic best alignments.
- [x] Built-in offline vocabulary and phrase templates for early trials.
- [x] Frontier prompt, Agent Skill, JSON import and optional local GGUF integration.
- [x] Corpus preparation from local, explicitly licensed astronomy passages with provenance and duplicate checks.

## First round of feedback

- [x] Save [first-pass frontier and local replies](TRIALS.md) for five fictional projects and one fresh example. Include download size, memory, time and examples of scientific errors.
- [x] Let users select words in a suggested name and keep them for the next round.
- [x] Handle common negation, preserve C++ and C#, and show the smallest spelling change that could help.
- [x] Use words from the description to fill in missing initials before a required phrase. Test MIST and six additional examples.

## Astronomy corpus

- [x] Prepare a [reproducible first snapshot](CORPUS.md#rebuild-the-first-real-astronomy-snapshot) across all six astronomy subfields. Keep provenance, separate training and validation, and check for overlap.
- [x] [Set aside records with conflicting notices or repeated prose](CORPUS.md#candidate-after-the-second-review). Recheck the 58,140 retained passages and split assignments.

## Local model experiments

- [x] Test local term extraction and compare to the same rules without weights. Both paths now cover 16 of [24 examples](TRIALS.md#asking-the-model-about-the-science).

## Distribution plan

See [where people will use BACKRONYM](ENDPOINTS.md) for the shared workflow and which model each interface uses.

- [x] [Package the Skill locally](SKILL.md) for Codex and Claude Code. Check discovery, installation, parity with the library and removal in temporary profiles. The checker uses an existing Python interpreter.
- [ ] Test Skill activation and upgrades in both hosts. Evaluate a checker for machines without Python. Confirm licensing, verify public discovery and obtain approval before submitting.
- [ ] Try the public demo on unfamiliar briefs only after the model offers useful names beyond the rules. Check queue behavior and costs. Evaluate [visitor authorization](HOSTED.md#possible-public-website-connection) separately from the free demo and the installed app.
- [ ] Link the plugin, public demo, PyPI package, source and model downloads from the project page and paper as each becomes available.

## Next work

- [ ] Try asking for the relationship between a method and its subject, with evidence. Check that any additional names make a correct scientific claim and help on fresh project descriptions.
- [ ] Improve variety and let users pin a phrase to particular target letters.
- [ ] Measure memory and time to a useful name on a reference laptop with a suitable local model.
- [ ] Show an editable brief extracted from a local PDF. Keep all text on the device.
- [ ] Review the candidate corpus for revisions, reuse rights, attribution, scientific notation, corrections and near duplicates before training.
- [ ] Adapt a compact model to astronomical prose. Teach the naming and revision task separately. Keep only changes that help on the example briefs.
- [ ] Export and check the chosen model in a standard checkpoint and a quantized format. Add opt-in, verified one-time downloads and a disconnected startup test.
- [ ] Choose a code license and confirm weights, corpus and distribution terms before a public release.
- [ ] Prepare the Python package, public model card and a quota-limited website demo. Recheck free hosting eligibility, current costs and privacy disclosures before enabling a remote service.
- [ ] Evaluate an [optional hosted model using the researcher's own OpenRouter account](HOSTED.md). Keep the default offline. Require preview, explicit consent and spending approval before enabling a paid integration.
- [ ] Write a short arXiv software note with real examples, practical limitations and installation instructions.
