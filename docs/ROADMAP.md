# BACKRONYM development checklist

**Release order.** Finish V1, finalize V2, then write and finish the paper by **December 31, 2026**. Hold the complete project for publication on **April 1, 2027**. See the [December delivery schedule](RELEASES.md#december-delivery-schedule).

The [original product plan](PLAN.md) is a snapshot of the agreed scope. Update this file when a change lands. Keep each follow-up small enough to review and test on its own.

## Current priorities

Follow the [19 December delivery plan](DELIVERY-PLAN.md).

- [x] Choose the [six-stage V1 workflow](V1-CONCEPTS.md). It met the practical tie criterion on 360 projects.
- [x] [Compare the trained models](V2-STAGES.md) in the same workflow on 1,000 projects. Test focused practice on 100. Stop training and keep the fully offline writer experimental.
- [x] Preserve the [connected demo](V2-DEMO.md) and private models. Verify [the software](V1-CHECKS.md) and run [a fresh offline installation](V2-OFFLINE.md#installation-check-on-20-december-2026).
- [ ] Review the proposed outline with Ben. Wait for his approval before writing the paper.
- [ ] Finish the paper and check the submission files. Keep the [live-account checks](V1-CHECKS.md#remaining-verification), distribution review and owner approvals separate from the development results.

## Earlier development record

The older experiments and checklists below record previous plans. Use the current priorities above to decide what to do next.

- [x] V1 starts with [assistant-led naming and revision](SCORING.md) using the shared checker. Keep the old generator as a control for tests.
- [x] Track mechanical acceptance, duplicate drafts and shortlist limits separately.
- [x] Evaluate [scientific usefulness on four new fictional projects](HOSTED-EXAMPLES.md#would-an-editor-keep-the-top-name) with and without required phrases in assistant simulations.
- [x] Compare scoring, letter highlights and phrase rules in the Skill, website and Python package on fixed drafts.
- [ ] Verify fresh live creation results and cost controls across interfaces.
- [x] [Prepare V2 inputs and first-attempt comparisons](V2.md) separately from V1.
- [x] Add the [V2a creation workflow](V2-CREATION.md) for optional local astronomy vocabulary, a frontier generation request and local evaluation.
- [x] Compare hybrid names with and without vocabulary hints on the same briefs using independent assistant batches and local astronomy review. Keep hints off by default.
- [x] Add [offline V2b creation](V2-CREATION.md#run-entirely-offline) using the same spelling checks and astronomy evaluation.
- [x] Compare the first offline demo with the unchanged local model and independent assistant generation.
- [x] [Compare first batches](V2-CREATION.md#how-to-compare-first-batches) on six new fictional projects with the same spelling guidance for both local writers. Verify a fresh installation of the private offline demo on Linux.
- [x] [Measure first attempts on 1,000 projects](V2-WIDE.md) and swap initials across disciplines on 100 of them. Compare the assistant and astronomy reviewers on the same drafts.
- [x] [Continue astronomy training](V2-ASTRONOMY.md) on excerpts from 10,237 additional papers. Measure language prediction on 256 other papers and repeat the saved-draft comparison with the new reviewer.
- [x] [Test a wider vocabulary](V2-WIDE.md#letting-the-writer-build-new-words) on 48 projects and support a separate experimental local bundle.
- [x] [Train the offline writer on 5,990 more name and acronym pairs](V2-WRITER.md). On the same 100 projects, the readers liked at least one displayed name on 10 before and 13 after. This finishes the planned comparison.
- [x] [Prepare two blind reviews](V2-CREATION.md#prepare-two-blind-reviews) of the same saved names and match votes by project and wording across independent shuffles.
- [x] [Resume a local comparison](V2-CREATION.md#resume-an-interrupted-comparison) without repeating a writer or reviewer call. Keep earlier results and count interrupted calls as failures.
- [x] [Match saved assistant proposals](V2-CREATION.md#match-a-saved-assistant-batch) to local first attempts by ID, brief, target and spelling limit. Give both writers up to three drafts.
- [ ] Review the private offline demo and its actual suggestions with Ben before deciding whether to pursue another writer. Keep the Codex Skill as the recommended entry point. Repair, required phrases and exclusions remain deferred to V3 or later.

## First offline prototype

- [x] Python library, CLI and loopback web UI with examples.
- [x] Build an [offline CLI and web archive](../README.md#try-it-locally) that runs with an existing Python interpreter and requires no pip installation.
- [x] Word and phrase locks, excluded terms, selectable spelling limits and deterministic best alignments.
- [x] [Check a locked technique against its object](PAIRED-LOCKS.md) for common constructions. Test swapped targets and spelling limits. [Try a short reply](PAIRED-LOCKS.md#does-the-question-help) without rewriting the project description.
- [x] Built-in offline vocabulary and phrase templates for early trials.
- [x] Frontier prompt, Agent Skill, JSON import and optional local GGUF integration.
- [x] Corpus preparation from local, explicitly licensed astronomy passages with provenance and duplicate checks.

## First round of feedback

- [x] Save [first-pass frontier and local replies](TRIALS.md) for five fictional projects and one fresh example. Include download size, memory, time and examples of scientific errors.
- [x] Let users select words in a suggested name and keep them for the next round.
- [x] Handle common negation, preserve C++ and C#, and show the smallest spelling change that could help.
- [x] Use words from the description to fill in missing initials before a required phrase. Test MIST and six additional examples.
- [x] Keep [initials-only names](HANDOFF.md#relaxing-the-spelling-with-a-phrase-locked) in the offline results when relaxing spelling with a locked phrase.

## Astronomy corpus

- [x] Prepare a [reproducible first snapshot](CORPUS.md#rebuild-the-first-real-astronomy-snapshot) across all six astronomy subfields. Keep provenance, separate training and validation, and check for overlap.
- [x] [Set aside records with conflicting notices or repeated prose](CORPUS.md#candidate-after-the-second-review). Recheck the 58,140 retained passages and split assignments.
- [x] [Replay the saved arXiv metadata sample](CORPUS.md#replay-the-arxiv-metadata-sample). Verify all 58,140 credits against the selection and compare rendering and declared licenses for the 690 papers in the sample.
- [x] [Check three marked abstracts against their PDFs](CORPUS.md#third-review-of-the-printed-abstracts). Set those records aside and verify all 58,137 retained passages, splits and credits.

## Local model experiments

- [x] Test local term extraction and compare to the same rules without weights. Both paths now cover 17 of [24 examples](TRIALS.md#asking-the-model-about-the-science).
- [x] [Compare methods on paired briefs](TRIALS.md#which-technique-belongs-to-this-project). Improve titles with a required technique or subject. Keep the quote-based model experiment separate because two titles claimed the wrong method.
- [x] [Check cross-sentence links](TRIALS.md#connecting-two-sentences) on ten more pairs. Explicit links help offline. A stricter prompt still attributed Saturn observations to Titan.

## Distribution plan

See [where people will use BACKRONYM](ENDPOINTS.md) for the shared workflow and which model each interface uses.

- [x] [Package the Skill locally](SKILL.md) for Codex and Claude Code. Check discovery, installation, parity with the library, local upgrades and removal in temporary profiles. The checker uses an existing Python interpreter.
- [ ] Test Skill activation and public upgrades in both hosts. Follow up on the [Linux runtime experiment](SKILL.md#could-the-checker-work-without-a-python-installation) with clean-machine and cross-platform checks. Verify public discovery and obtain approval before submitting.
- [ ] Try the public demo on unfamiliar briefs only after the model offers useful names beyond the rules. Check queue behavior and costs. Evaluate [visitor authorization](HOSTED.md#browser-client) separately from the free demo and the installed app.
- [ ] Link the plugin, public demo, PyPI package, source and model downloads from the project page and paper as each becomes available.

## Earlier backlog

Some ideas remain deferred. This list predates the six-stage comparison.

- [ ] Test clarification with human readers, longer answers and competing targets. Keep any automatic answer experimental until it reliably preserves the science.
- [ ] Improve variety and let users pin a phrase to particular target letters.
- [ ] Measure memory and time to a useful name on a reference laptop with a suitable local model.
- [ ] Show an editable brief extracted from a local PDF. Keep all text on the device.
- [ ] Review the candidate corpus for revisions, reuse rights, attribution, scientific notation, corrections and near duplicates before training.
- [ ] Adapt a compact model to astronomical prose. Teach the naming and revision task separately. Keep only changes that help on the example briefs.
- [x] Add [verified one-time setup](V2-OFFLINE.md#download-the-public-files-once) for the existing base model and Linux runtime files. Keep naming offline.
- [ ] Confirm the final adapter exports, distribution terms and disconnected startup for the selected kit before release.
- [x] Adopt the [MIT License](../LICENSE) for the original code, Skills and documentation.
- [ ] Confirm terms for weights, corpus and distribution before a public release.
- [ ] Prepare the Python package, public model card and a quota-limited website demo. Recheck free hosting eligibility, current costs and privacy disclosures before enabling a remote service.
- [x] Add a [browser client](../web/README.md) with separate naming and review forms, direct OpenRouter authorization and simulated tests. A live owner trial is pending.
- [x] Add [opt-in OpenRouter requests](HOSTED.md) to Python and the CLI with an exact preview and explicit approval. The loopback web app stays offline.
- [ ] Write a short arXiv software note with real examples, practical limitations and installation instructions.
