# BACKRONYM development checklist

The [original product plan](PLAN.md) is a snapshot of the agreed scope. Update this file when a change lands. Keep each follow-up small enough to review and test on its own.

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

## Next work

- [ ] Find missing initials around a required phrase using words from the description. Try fresh projects including MIST.
- [ ] Improve variety and let users pin a phrase to particular target letters.
- [ ] Measure memory and time to a useful name on a reference laptop with a suitable local model.
- [ ] Show an editable brief extracted from a local PDF. Keep all text on the device.
- [ ] Assemble a rights-reviewed corpus across astronomy subfields. Spot-check normalization, scientific notation, duplicates and source attribution.
- [ ] Adapt a compact model to astronomical prose. Teach the naming and revision task separately. Keep only changes that help on the example briefs.
- [ ] Export and check the chosen model in a standard checkpoint and a quantized format. Add opt-in, verified one-time downloads and a disconnected startup test.
- [ ] Choose a code license and confirm weights, corpus and distribution terms before a public release.
- [ ] Prepare the Python package, public model card and a quota-limited website demo. Recheck free hosting eligibility, current costs and privacy disclosures before enabling a remote service.
- [ ] Write a short arXiv software note with real examples, practical limitations and installation instructions.
