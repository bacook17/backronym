# BACKRONYM development checklist

The [original product plan](PLAN.md) is a snapshot of the agreed scope. Update this file when a change lands. Keep each follow-up small enough to review and test on its own.

## First offline prototype

- [x] Python library, CLI and loopback web UI with examples.
- [x] Word and phrase locks, excluded terms, selectable spelling limits and deterministic best alignments.
- [x] Built-in offline vocabulary and phrase templates for early trials.
- [x] Frontier prompt, Agent Skill, JSON import and optional local GGUF integration.
- [x] Corpus preparation from local, explicitly licensed astronomy passages with provenance and duplicate checks.

## Next work

- [ ] Save responses from a frontier model for the five [baseline briefs](BASELINE.md). Run the verifier on the raw drafts. Identify examples that miss the science or make poor use of internal letters.
- [ ] Run a small chat model on the same examples using real GGUF weights. Record download size, memory and time to a first useful name on a reference laptop.
- [ ] Improve candidate diversity and lock handling using failed examples. Show the exact rule preventing a near match. Add explicit letter anchors for locks.
- [ ] Show an editable brief extracted from a local PDF. Keep all text on the device.
- [ ] Assemble a rights-reviewed corpus across astronomy subfields. Spot-check normalization, scientific notation, duplicates and source attribution.
- [ ] Adapt a compact model to astronomical prose. Teach the naming and revision task separately. Keep only changes that help on the example briefs.
- [ ] Export and check the chosen model in a standard checkpoint and a quantized format. Add opt-in, verified one-time downloads and a disconnected startup test.
- [ ] Choose a code license and confirm weights, corpus and distribution terms before a public release.
- [ ] Prepare the Python package, public model card and a quota-limited website demo. Recheck free hosting eligibility, current costs and privacy disclosures before enabling a remote service.
- [ ] Write a short arXiv software note with real examples, practical limitations and installation instructions.
