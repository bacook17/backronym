# BACKRONYM project history, design and engineering handoff

**Owner** · B. A. Cook (Ben Cook, `bacook17`)

**20 December update.** Follow the [current delivery plan](DELIVERY-PLAN.md). Use the [six-stage V1 creation workflow](V1-CONCEPTS.md) as the comparison reference. Python, the [Codex and Claude Code Skill](SKILL.md) and the [browser client](../web/README.md) use separate vocabulary, writing and assessment steps. A host may perform the steps in one conversation. Opt in from the command line with [`--staged`](HOSTED.md#preview-the-full-creation-workflow). The default OpenRouter command keeps its single request.

**Private build verified.** The [software snapshot](https://github.com/bacook17/backronym/commit/514a798c7e4c9e0b87fb7c56279f19e4695c8c11) and separate model files are preserved. We checked [installation, upgrade and browser behavior](V1-CHECKS.md) and [ran both V2 paths from a fresh Linux installation](V2-OFFLINE.md#installation-check-on-20-december-2026). The connected writer is the recommended demo. The local writer can make a good name for TIDES and still struggle on the wider comparison. Keep the private models, credits and exact base version together.

**Website on this branch.** Ordinary creation now requires up to three separate approvals. The writer sees all terms, the browser checks spelling and the review receives only the brief and distinct matches. Replaying 1,000 reference projects and eight demo cases in Chromium matched Python on all 2,974 previews, scores and displayed rankings. Fifty projects skipped review after validation. These were saved replies. The browser uses OpenRouter with the visitor’s account. It does not run the private adapters. The hosted version has not been updated.

**Terminal.** The [first example](../README.md#use-your-own-openrouter-account) previews staged creation without a key. Each live prompt shows the model and output cap. After the first approval, an interrupted attempt reports the number of approved requests. An empty result distinguishes no drafts, spelling failure and missing favorable reviews. Confirm actual charges with OpenRouter. These changes preserve the prompts and scores used for comparison.

**20 December model comparison.** All four combinations of local and Codex models went through the same six stages on [1,000 development projects](V2-STAGES.md). Pairing the local astronomy model with a Codex writer produced an agreed name on 819. The [spelling-guided check](V2-CREATION.md#try-the-spelling-guided-writer) on 100 projects recovered many valid spellings. A separate [focused vocabulary test](V2-STAGES.md#did-better-lists-yield-better-names) yielded three fully local successes on the 61 targets of five to eight letters. All three had five letters.

**Training stopped after one [targeted comparison](V2-STAGES.md#did-practice-with-vocabulary-help).** With fresh readings of the same 61 projects, the previous writer scored six and the updated writer nine. Excluding projects with interrupted reviews gave six and seven out of 56. Keep the fully offline writer experimental.

**[Private V2 demo](V2-DEMO.md).** The local astronomy model supplies vocabulary and assesses names. Codex writes the names and needs a connection. On eight new, deliberately plausible projects the two AI readers agreed on a displayed suggestion for each. Only two had a short agreed name. Use the installed `backronym.astronomy` module to run this sequence with a writing callback, hand off a draft to a connected assistant or test the separate offline writer. The earlier `backronym.creator` command follows a different workflow. Keep the final twelve projects sealed.

**[Codex and Claude Code](SKILL.md#optional-local-astronomy).** The default Skill still uses the assistant for all three tasks and keeps the brief out of its packaged checker. With an explicit request, a separate installation and a private model folder, the assistant can use the local astronomy helper for terms and assessment. The assistant still sees the brief and writes once. Both installed plugins passed the activation check and replayed fixed TIDES replies. These checks used a simulated provider and no weights.

**Snapshot** · 20 December 2026 · Python prototype `0.1.0.dev3` · [GitHub repository](https://github.com/bacook17/backronym)

**Working expansion** · **B**uilding **A**cronyms from **C**ontext and **K**eywords — **R**everse **O**ptimization of **N**ames for **Y**ou and **M**e

An astronomer has a name in mind before the project has a formal title. They want to call their new code **FRIDAY**. They know exactly what the code does. They need a few expansions that describe the work so naturally that a collaborator would be happy putting one in the abstract.

**Build that naming tool.** Give the astronomer control over the words they care about and how far to bend the spelling. Let them try it immediately on the web and use it privately on a laptop. The longer-term goal is a downloadable, open-weight model fluent in the language of astrophysics, accompanied by a polished Python package and a short, memorable arXiv software paper.

**Start here.** The [quick guide](../README.md#where-to-start) separates the assistant Skill, OpenRouter client and template demo from the private trained models. In the [V2 creation workflow](V2-CREATION.md), one model writes names and another evaluates them. The offline experiment uses a trained local writer. The hybrid experiment uses a hosted writer. Both use the local astronomy reviewer and require private model files.

## Earlier comparisons and their limits

These tests used other prompts, other spelling costs or no explicit vocabulary pass. Use them for history only. Evaluate the saved models on new or verified, matched attempts in the full workflow before drawing conclusions about V2.

**Expanded baseline.** On [1,000 different projects and acronyms](V2-WIDE.md), two blind AI readers agreed on at least one useful suggestion for 943 projects with the Codex Skill instructions and 44 with the private offline demo. The offline writer found a useful draft on only 45 projects before any scientific review. Even when the initials came from a known expansion, it succeeded on 38 of 100 projects. This is a development comparison. People may judge the results differently.

**Acronym fit.** For the same 100 projects, Codex found an accepted expansion using [every content word’s initial and no internal letters](V2-WIDE.md#how-much-did-the-names-have-to-stretch) on 76 with their own letters and five after swapping the letters across fields. This follow-up check helps distinguish a clean fit from a long workaround. Extra words are still allowed.

**Astronomy training.** We trained the reviewer on [short excerpts](V2.md#reproduce-the-larger-astronomy-training-inputs) from 10,237 more papers for $0 in additional charges. It [predicted the text better](V2-ASTRONOMY.md) on 248 of 256 separate papers. On 200 projects, both reviewers kept a useful offline name on eight. With Codex drafts, useful first choices rose from 177 to 179 but one more project lost its last useful name.

**Writer experiment.** [Letting the writer build new words](V2-WIDE.md#letting-the-writer-build-new-words) helped on seven projects and hurt on three. The new search found a useful name on nine of 48 projects but left 19 without a finished draft. The [experimental local bundle](V2-CREATION.md#writing-with-subwords) pairs this search with a prompt that includes the letters. Existing bundles keep their original behavior.

**Writer training complete.** The [100-project comparison](V2-WRITER.md) used the same prompt, search and original astronomy reviewer on both sides. After one pass on 5,990 more acronym and name pairs from 538 new projects, the readers liked a displayed name on 13 projects, up from 10. Twelve gained a useful result and nine lost one. On four of the 13 the writer just spelled out the letters alongside a description. Even the same archived names earned different verdicts on a second reading.

**Source check.** [None of the 297 saved drafts](V2-WRITER.md#did-any-draft-repeat-a-training-name) appeared in full in the credited abstracts, titles or training names. The longest shared run with the writer's training answers was three words. This limited check leaves the scores, training pause and [distribution review](CORPUS.md#access-licenses-and-sharing) unchanged.

**End of the earlier training phase.** Keep the twelve final projects sealed. Use the development projects to test the existing weights in the shared workflow before deciding whether to train again. Keep V2 separate from main.

**Testing the website and Python together.** The V2 branch now includes the poster design and [More options](HOSTED.md#more-options-from-a-previous-result). A follow-up can use a favorite as a style guide while keeping the original brief. In the MAP test, both clients filtered a repeat and accepted “Measuring Small Asteroid Rotation Periods” using initials only. The two extra words lowered the score. The [reference prices](../web/README.md#hosting-and-maintenance) were checked on December 17. The replies and sign-in tests were simulated. Live charges and name quality still need a [real account check](V1-CHECKS.md#remaining-verification). The hosted site has not been updated from this branch.

**Private upgrades.** [Check an upgrade](V1-CHECKS.md#verify-a-private-upgrade) before using the new helper. Earlier Python builds shared a version and pip could leave the older command installed. The current Python build is `0.1.0.dev3` and both Skill plugins are `0.1.0-dev.3`. To install the [experimental offline runtime](V2-OFFLINE.md), use `.[local-v2]`. Existing private archives retain their original versions.

**Preparing the offline demo.** The [one-time setup tool](V2-OFFLINE.md#download-the-public-files-once) verifies the public Qwen3 base and six Linux CPU dependencies. It can fetch missing files with explicit `--download`. The trained adapters and tokenizer are still supplied separately. No naming request ever triggers these downloads.

**Separating writing from review.** A [comparison helper](V2-CREATION.md#compare-the-two-adapters-on-the-same-drafts) lets each reviewer assess the same first drafts. Use the [private recorder](V2-CREATION.md#resume-an-interrupted-comparison) to keep finished drafts and grades across a restart. A lost model call counts as a failure and receives no retry. The recovery tests used simulated responses. The completed experiments and the twelve reserved cases are unchanged.

**Matching the assistant.** [Check the saved assistant inputs](V2-CREATION.md#match-a-saved-assistant-batch) before shuffling names for the readers. That comparison allowed up to three raw drafts per writer, including spelling misses and repeats. The Skill now asks for up to five new names. The legacy `proposals` format accepts six.

**Blind reading.** [Prepare two private reviews](V2-CREATION.md#prepare-two-blind-reviews) from the saved batches before counting votes. Each reader sees the valid names once per project in shuffled order, including drafts that never reached a shortlist. Match decisions by project and name, even for repeated acronyms.

**Reading saved results.** The [first-batch report](V2-CREATION.md#check-the-science-of-saved-names) can count scientific problems that both readers found in the same name. It counts distinct drafts and displayed suggestions separately, and shows how many projects still have a useful name after ignoring direct repetitions of the acronym. For [shared drafts](V2-CREATION.md#count-a-shared-batch-once), the report can count each generation once and separate unrated names from deliberate rejections. This analysis leaves the app's results unchanged.

**Earlier assistant creation.** The old comparison combined drafting and grading in one batch. The [Skill](SKILL.md) now follows the explicit vocabulary, writing and assessment stages. The earlier proposals format remains available for replay.

**V2 branch, 14 December.** Keep V2 separate from main. Ben approved staged Qwen3-1.7B training with a revised $50 total ceiling. The [19-abstract test](V2-ADAPTER.md) and [761-abstract run](V2-ASTRONOMY.md) both started with unchanged weights and cost $0. On the same 83 validation abstracts, perplexity fell 1.91% and 15.64% respectively. This measures language prediction. The [four-way naming comparison](V2-NAMING.md) found no local title that both AI editors would use as written. The [larger collection](V2-COLLECTION.md) includes these 761. The [pilot plan](V2-PILOT.md#what-happens-after-the-first-19-abstracts) records the earlier scale limits.

**Naming data.** Of 250 [source title examples](V2-TITLES.md#selection-for-the-private-trial), 200 passed review for the private spelling exercise. After training on creation and missing-word repair, only 2 of 29 drafts passed the rules. Starting with astronomy training yielded 1 pass in 30 drafts. The title labels supply no target scores or scientific judgments. Review the [source evidence](V2-SOURCES.md) before using any of the 30 example conversations.

**Scientific accuracy.** All four models approved every original on the [separate revision controls](V2-DIAGNOSTICS.md), including three errors. Asking for the title directly yielded no gain in new first drafts that passed the spelling and phrase checks. On six projects, [both methods of enforcing initials and required phrases](V2-BRIEFS.md) passed the rules on all 12 drafts each. Neither produced a usable title. Keep these adapters private.

**Short briefs.** The median description length was 173 words in training and 15.5 words on the six public projects. Extracting single sentences from other papers yielded 402 candidate pairs. Only 11 of 30 sampled pairs passed both editors on clarity, scientific support and usefulness. Seek complete examples with documented permission before proposing another trial.

**What the title training changed.** All three adapted models assigned higher probability to each of [40 reference titles](V2-REPLAY.md) given the correct words so far. On 21 new titles the combined model started with the right letter 12 times, down from 20 before training. Both adapters trained on titles reproduced one recorded answer in an isolated offline process. The unchanged model gave a different answer. The astronomy-only replay was interrupted.

**Offline installation.** The [Linux CPU guide](V2-OFFLINE.md) covers the trained writer and plain GGUF. A fresh dev2 installation passed dependency and native import checks without model files. The [private writer check](V2-WRITER.md#reproducibility) used the earlier research package. In the original baseline check SPIN yielded no eligible title and DUST had five rejected drafts. Reusing a shared prompt prefix reproduced the DUST discrepancy despite the same seed. New local evaluations reset context between projects. Recheck the final bundle before distribution.

**Long offline tests.** The [local recorder](V2.md#recover-an-interrupted-local-run) saves each first attempt. After a stopped process, resume with the same command and `--resume`. An interrupted answer counts as a failure. Keep the progress file private.

**Before testing adapted weights.** [Compare training stages](V2.md#compare-local-training-stages) with distinct checkpoint identifiers and matching inference settings, including weight precision. The default local model received a shorter prompt than the proposed naming examples use. The [matched tokenizer option](V2-PREFLIGHT.md#match-the-actual-local-prompt-to-the-training-format) reproduced every input token on all 30 examples and both six-project prompt sets. Use it on the unchanged model and each adapted copy. On [matched prompts](V2-BASELINE.md#does-matching-the-proposed-training-prompt-change-the-result), the unchanged model gave no usable first choices with ordinary decoding. Requiring initials produced one, DUST, while missing every error in the submitted names.

**Earlier quantized scientific review.** [Judging titles on their own](V2-SCIENCE.md) let the unchanged model catch all three earlier errors. On six fresh projects it accepted both the accurate title and a misleading one every time. Before adding teaching material, run the [wording check](V2-SCIENCE.md#what-follows) with both titles per project, including the inaccurate ones. The application is unchanged.

**Earlier quantized comparison.** On [six fictional development projects](V2-BASELINE.md), two independent AI editors accepted first choices for six projects from the assistant and zero from the unchanged local model. Eighteen of twenty local drafts failed hard rules. [Four worked examples](V2-BASELINE.md#do-four-worked-examples-help) produced six drafts that all started with the wrong letter. [Requiring the initials while writing](V2-BASELINE.md#can-the-model-write-a-usable-title-if-we-enforce-the-initials) raised the number of usable first choices to one of six. All 20 drafts spelled the target, but nine missed a required phrase. On [six additional revisions](V2-BASELINE.md#can-an-assistant-recognize-an-already-accurate-name), the local model accepted all six originals, missing all three scientific errors. All three drafts that passed the rules copied the original. The assistant correctly judged all six and blind editors kept five first choices. These are development simulations. The private final test remains sealed. The [tokenizer and compute checks](V2-PREFLIGHT.md) counted 15.91 million training-candidate tokens without updating weights.

**V1 status.** [Main at b256946](https://github.com/bacook17/backronym/commit/b256946) includes the poster design and More options. The owner-only site was updated to version 8 on 13 December 2026 after approval. The deployed static files matched main at that commit. All 19 browser workflow tests passed with simulated provider replies. This V2 branch diverged earlier. Start with the [verification record](V1-CHECKS.md) for tested workflows and remaining account and distribution checks.

**Earlier V1 experiments.** The offline app, CLI and Python library run today. Check the [astronomy corpus review](CORPUS.md) for the latest counts and exclusions before using the data. In [24 fictional cases](TRIALS.md#asking-the-model-about-the-science), adding the experimental model produced the same shortlists as the revised offline rules. Both found names for 17 projects. The [cross-sentence experiment](TRIALS.md#connecting-two-sentences) found five supported titles and one wrong one with a stricter question on ten pairs. The model still assigned Saturn's observations to Titan even with a verbatim quote. Both question variants remain outside the app. V1 does not use the V2 adapters.

**V1 direction from Ben, 13 December.** Prioritize frontier-assisted naming, critique and revision for V1. Use the hand-written generator as a test baseline. The [Skill review workflow](SCORING.md) now combines spelling and project fit into one score per suggestion. It runs in the existing assistant session. Python can replay ratings or send an approved request to OpenRouter. Next, compare first-pass draft acceptance and the quality of the best names on fresh briefs. Use the same brief and phrase constraints across interfaces. Reserve astronomy adaptation and task training for V2.

**Short-brief replay.** [Four fictional projects](HOSTED-EXAMPLES.md) kept at least one match each after removing the minimum number of suggestions. The assistant trials exercise prompt wording and local checks. Real provider performance is still unverified.

**Data rights.** [The access and licensing review](CORPUS.md#access-licenses-and-sharing) distinguishes CC0 metadata, paper licenses, Kaggle service terms and future model rights. Keep the hosted snapshot private. A [direct arXiv pilot](V2-DIRECT.md) produced 844 abstracts independently of Kaggle. The [unchanged quantized language baseline](V2-DIRECT.md#first-language-baseline) scored all 83 validation abstracts at 14.0165 perplexity. The other 761 were used in the astronomy experiment and are already included in the larger collection. Preserve the paired credits. No dataset or weight release is approved.

**Local vocabulary experiment.** [Adding related astronomy terms](VOCABULARY.md) produced zero spelling matches on three fictional briefs. The same model without hints also produced zero. These results cover one small model and leave the website unchanged.

## 1. The 2019 origin

Cook wrote [ACRONYM — Acronym CReatiON for You and Me](https://arxiv.org/abs/1903.12180v1) in graduate school at the Center for Astrophysics, Harvard & Smithsonian. The preprint appeared in astro-ph.IM on 28 March 2019. The manuscript is dated April 1. It was a working Python tool wrapped in an April Fools paper about the hours astronomers spend naming surveys, simulations, software and meetings.

The joke depended on a real convention. Astronomers happily extract several letters from one word, skip others, and capitalize the middle of a word to obtain something pronounceable. The paper cites **BATMAN** (“BAsic Transit Model cAlculatioN in python”) and **ENIGMA** (“EvolutioN of Grains in the MAgellanic clouds”). Even the title of ACRONYM demonstrates the technique.

In the [original repository](https://github.com/bacook17/acronym), the user supplies a **fixed phrase**. The program searches a vocabulary of possible short words. A match must start with the phrase's first letter and occur in order. For example, “the long name of your very fancy project” can yield TEAPOT. A recursive search selects one realization and highlights it. The published CLI used NLTK word lists, optionally filtering to Brown or Gutenberg, with a default search length of four to eight letters. The paper describes sorting by length and alphabetically. The later [v2 scoring code](https://github.com/bacook17/acronym/blob/584c84497f8ed8bac66e246e9b9e52b4ea86391b/acronym/scoring.py) already rewards word initials and other favorable positions. Its [matcher](https://github.com/bacook17/acronym/blob/584c84497f8ed8bac66e246e9b9e52b4ea86391b/acronym/acronym.py) still returns a single feasible alignment.

Section 3 identifies the decisive limitation. An ideal name might require exchanging two words or replacing one with a synonym. The user had to do that work. Cook closed the discussion with a prediction.

> Future advances in AI should hopefully bring automated project naming into the realm of possibility.

BACKRONYM picks up that sentence. **The word is now fixed, and the long phrase is free to change within the bounds of the science.** Modern models can propose terminology and paraphrase. A small deterministic program can prove the spelling and explain exactly how much flexibility a name required. Preserve the original paper and repository as historical references. Development belongs in a separate repository.

## 2. Decisions that shape the product

Cook wants something colleagues will actually install and use. Preserve the wit in the name, examples and eventual paper. Make the interface, quality of the names and installation experience professional enough to trust with real work. Start with astrophysics because the vocabulary and culture of naming are central to the idea.

| Decision | Reason and consequence |
| --- | --- |
| Start with a desired acronym and a brief | A user already knows the word they want. Let a sentence suffice. Later, extract an editable brief from a supplied paper. |
| Support iteration | A near miss is valuable. Keep “Radio Interferometric Data”, exclude “Fast”, then regenerate the rest. Preserve previous constraints unless the user changes them. |
| Make forcedness explicit | Some users insist on initials. Others will accept the Y in Python. Highlight the evidence and let the user decide. |
| Preserve scientific meaning | A name that introduces a false claim fails. Never assume a project is fast, all-sky, Bayesian or an imaging pipeline just because those letters help. |
| Make local use fully offline | Unpublished manuscripts and grant ideas must be usable without sending text away. After setup the local workflow should need neither a network nor an account. |
| Train on astrophysics prose | Learn how terms relate to each other in context. The proposed corpus consists of scientific passages. A catalog of existing acronym expansions would miss the intended learning signal. |
| Keep the comparison practical | Establish a strong frontier-model baseline on a few examples. Use it to improve the tool. There is no formal research study to run. |
| Avoid ongoing inference bills | Aim for zero recurring compute charges. Account for training and evaluation costs separately. |

**Deliberately out of scope** are LaTeX export, existing-name or collision searches, preference learning, a census of naming conventions, experiments on the cost of spelling constraints, a human-versus-AI study, a public quiz, and a months-long research program. The release is focused on usable software.

## 3. What a good result looks like

### The radio software case

The user wants FRIDAY for a Python package that fits parametric models to radio interferometric visibilities using automatic differentiation. They lock “Radio Interferometric Data”, exclude “Fast” and allow one internal letter.

- **F**itting **R**adio **I**nterferometric **D**ata with **A**utodiff in P**y**thon gives the action, data, algorithm and language.
- **F**ramework for **R**adio **I**nterferometric **D**ata **A**nalysis in P**y**thon is a broader alternative. It leaves out the distinctive fitting method.

Both were produced by the prototype. Neither introduces a speed claim. The Y is internal. With this same brief, changing the limit to zero should remove these proposals. If no proposal qualifies, explain what could change and let the user decide. Do not relax the rule automatically.

### Relaxing the spelling with a phrase locked

A researcher can keep “Stellar Pulsations” and ask for WASP. “Use wavelet analysis to study stellar pulsations” yields **Wavelet Analysis of Stellar Pulsations**. The offline tool keeps the initials-only matches first when the researcher permits internal letters. This applies to locked offline requests, including the offline part of local term extraction. Imported answers and model-written titles remain separate.

Run `python -m unittest discover -s tests -p test_strict_examples.py` after installation. At [a5f23ce](https://github.com/bacook17/backronym/tree/a5f23ce), allowing one internal letter kept the top initials-only title for just two of seven requests (the six strict examples and WASP). The same seven requests now retain all seven top titles at one, two and unlimited internal letters.

### The disk science case

Keep FRIDAY and change the brief to “A search for faint rings in disks around young stellar objects”. Remove the radio lock and require initials. The prototype produces **F**aint **R**ing **I**dentification in **D**isks **A**round **Y**SOs. Here YSOs is a standard astronomical abbreviation for young stellar objects. The target needed a different solution because the science changed.

These two cases form a useful demonstration for the paper. They are tests of behavior, not phrases to hard-code. Also try a new target and a less familiar subject. A system that succeeds only on its examples is still a prototype.

### The intended workflow

Enter a target, paste a description, and choose any constraints. For a full manuscript, the future reader should distinguish the authors' contribution from cited instruments, comparison methods, and future plans. Show an editable summary before naming. Propose a few genuinely different options, show the contributing letters without disturbing ordinary capitalization, and support locking, excluding, revising and copying a phrase. Prefer two useful names over five variations padded with filler.

### Locking both a technique and an object

[Try the paired examples](PAIRED-LOCKS.md) before changing how locks work. USBS can give **Ultraviolet Spectroscopy of Blue Stragglers**. If the spectroscopy is for a different population, that name would be misleading. The revised offline tool declined all 18 unsupported pairings but also missed nine supported ones, including every one of five fresh projects. A researcher could recover each miss by explicitly stating the relationship. Direct local model drafts yielded no usable names on this set. The [optional offline follow-up](PAIRED-LOCKS.md#does-the-question-help) asks what the team studied. Across 24 development pairs the tool found ten supported names unaided, 22 with a free reply and 24 with a short reply from simulated readers. None of these three approaches returned a name on the swapped examples. This is a simulation. The small model answering instead added five supported names and two false claims. Keep that experiment outside the app. On [six further pairs](PAIRED-LOCKS.md#six-further-pairs-with-longer-answers), longer simulated answers yielded two supported names and zero wrong ones. The model yielded two of each. Try ordinary sentences and real researchers next. Preserve the option to decline ambiguous claims.

## 4. What exists today

The first implementation was divided across six GPT-6.2 Sol agents in separate Git worktrees. The branches for alignment, suggestions, model support, CLI, web UI, corpus preparation and a follow-up Agent Skill were integrated locally. Shared request types, validation, ranking, the HTTP server, packaging, continuous integration configuration and end-to-end checks connect the parts.

| Area | Source of truth in the checkout | Current behavior |
| --- | --- | --- |
| Public API | `src/backronym/types.py`, `engine.py`, `verification.py`, `__init__.py` | Immutable requests and results. One pipeline validates input, chooses a provider, rejects invalid names, deduplicates and ranks. |
| Spelling | `src/backronym/align.py` | Dynamic programming finds a least-cost legal alignment in a proposed phrase. Whole-word checks enforce required and forbidden terms. |
| Local suggestions | `src/backronym/suggest.py`, `compose.py` | Astronomy vocabulary, templates and words from the brief. Try additional combinations for strict locked names. No model download is required. |
| Model paths | `src/backronym/models.py`, `terms.py`, `skills/backronym/SKILL.md` | Export a prompt, import JSON answers, or use a local chat GGUF to draft names or extract scientific terms. |
| User interfaces | `src/backronym/cli.py`, `server.py`, `static/` | Command line, text files, stdin and a loopback-only web app with local assets, examples, letter highlighting, copy and refinement. |
| Corpus | `tools/select_arxiv.py`, `tools/prepare_corpus.py`, `tools/split_corpus.py`, [corpus guide](CORPUS.md) | Prepare licensed astronomy abstracts, retain credit and separate validation by source and text. |
| Checks | `tests/`, `tools/check_ui.py`, `.github/workflows/tests.yml` | Unit and integration tests, optional Chromium checks and a GitHub Actions matrix. |

**Important boundaries.** The app accepts text. The Skill can use a manuscript already accessible to its host, but PDF extraction in the app is pending. Word locks preserve contiguous wording and order, ignoring case and whitespace. Pinning a phrase to particular target letters is pending. The app lets users select whole words in a result, keep them for the next round and remove them by keyboard. The [first comparison](TRIALS.md) records real frontier responses and local GGUF inference. The original 58,140-record review collection includes three passages with editorial markup. Use the 58,137-record subset for further quality and rights checks. No package, weights or hosted service have been published.

## 5. How the engine makes a decision

For ordinary new names on this branch, use the [creation rules](V2-CREATION.md).
The Skill, OpenRouter command, browser and local V2 writer can all skip
extra content words with a penalty at zero internal letters. Run
`python -m unittest discover -s tests -p test_interface_parity.py` with
the [browser test dependencies](../web/README.md) to check the MAP example
across the assistant, simulated provider and browser. The rules below
describe the older template generator.

1. Normalize the request. Targets currently contain 2–16 ASCII letters. Descriptions are limited to 12,000 characters. The caller may set up to 12 locks and 12 exclusions, an internal-letter limit, and a shortlist size of 1–10. The default is five results with one internal letter allowed.
2. Choose one draft source. The default uses local rules. Explicit `model_path` selects direct GGUF drafting. Explicit `terms_model_path` combines offline drafts with suggestions assembled from model-extracted terms. Explicit `answers` imports JSON. Failures do not trigger a silent switch to another provider. Reject oversized or malformed candidate text and check each complete locked or banned phrase.
3. Align letters in order from the first initial. In ordinary creation, zero internal letters still allows extra words. A skipped content word costs five alignment points. Connectors such as “of” can be skipped for free. Legacy template, phrase-constrained and existing-name checks still require each content initial at zero. Hyphens separate words.
4. Score the best spelling. Each internal letter costs 4. Entering a word internally or jumping within it adds 5 plus the gap length. Skipping a content word costs 30. Tie breaks favor fewer internal letters, then earlier character positions. The engine adds the draft's zero-based rank and sorts by increasing total. These are adjustable engineering choices.
5. Return the phrase, original character offsets, and internal count. The local app uses `GET /api/status` and `POST /api/generate`. Both CLI and web consume the same Python results. Only the mechanical constraints are guaranteed. No automatic scientific fact checker or learned ranking model exists.

**Known failure modes.** Unusual targets often produce no drafts. A short common acronym may yield repetitive variants. A proposed synonym can change the science, particularly with negation or an unfamiliar technique. A user may accept all-initial spellings that skip a content word even though zero mode currently forbids them. Preserve these distinctions when diagnosing failures. Check whether a good draft was absent, filtered out or merely ranked too low.

## 6. Open the project and reproduce the current behavior

**Merge authority.** Read [AGENTS.md](../AGENTS.md) before integrating work. Ben authorizes Codex to merge routine internal changes after an independent agent review, resolution of significant findings and passing CI. External contributions, major architecture changes, model and training decisions, spending, releases, deployment and permissions require his explicit approval. This delegation does not change GitHub access or override branch protections.

**Git checkpoint.** Start with the latest reviewed `main` at [bacook17/backronym](https://github.com/bacook17/backronym). Check active branches and pull requests before starting a change. The [2019 ACRONYM repository](https://github.com/bacook17/acronym) remains a separate historical reference.

```sh
git clone https://github.com/bacook17/backronym.git
cd backronym
git branch --all
git status --short --branch
git log -5 --oneline
```

If `examples/strict.json` is absent on main, run `git switch feat/strict-names` after cloning. On an existing checkout, check for uncommitted work first. Coordinate future work with focused branches and pull requests. When delegating, use Sol-level or stronger coding agents where available, with one integrator responsible for shared contracts and end-to-end checks.

### Local quickstart

Use Python 3.10 or newer. From the source root, build a portable CLI and web archive with the standard library.

```sh
python tools/build_app.py dist/backronym.pyz
python -ISB dist/backronym.pyz web --no-browser
```

Copy the archive to run it elsewhere without pip. Build to a fresh path when updating. The archive uses the machine's Python and includes the offline generator and web assets.

For development, use a virtual environment and run these commands from the source root.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
backronym FRIDAY 'A Python package that fits radio interferometric visibilities using automatic differentiation.' --lock 'Radio Interferometric Data' --ban Fast --max-internal 1
backronym FRIDAY 'A search for faint rings in disks around young stellar objects' --max-internal 0 --json
backronym web --no-browser
```

The last command serves the interface at `http://127.0.0.1:7860/` until Ctrl+C. Choose `--port 0` for a free port. Without installing anything, a POSIX shell can run `PYTHONPATH=src python -m backronym web`. In PowerShell set `$env:PYTHONPATH = "src"` and then run `python -m backronym web`. The interface is designed for loopback. Do not expose this server directly to the public internet.

```python
from backronym import Request, generate

brief = Request("BEAR", "A tool for retrieving exoplanet atmospheres from transmission spectra using Bayesian inference", max_internal=0)
for item in generate(brief).candidates:
    print(item.phrase, item.positions)
```

The expected expansion is **B**ayesian **E**xoplanet **A**tmosphere **R**etrieval. Character offsets index the returned phrase, not the input brief.

**Verification record.** The first prototype passed all five hosted checks across Linux, Windows and macOS. The second iteration was also checked locally on Linux with Python 3.12 and 3.13. A separate headless Chromium check passed at widths of 1400, 390 and 320 pixels. It tested generation, letter highlighting, copying, exclusion and regeneration, the strict empty state, example switching, horizontal fit and local-only page requests. The script is `tools/check_ui.py` and requires Playwright and Chromium. The screenshot is `docs/images/local-example.png`. The new browser checks cover keeping a phrase across letter highlights, regeneration and keyboard removal. Real model timings are for a shared Linux machine. A laptop trial is pending.

## 7. The model and data strategy

There are three distinct jobs. A model that writes plausible astrophysics prose may still struggle to spell a prescribed word. A model that spells it perfectly may invent a telescope or method.

**First, reproduce the frontier baseline.** Use [the five fictional cases](../examples/briefs.json) covering FRIDAY, LENS, DUST, ORBIT and PULSE. Export prompts with `--prompt` or `backronym.models.build_prompt`. Give each to a fresh frontier model session. Record the raw answer before editing it. Import it with `--answers` or `generate(brief, answers=text)`. The expected JSON shape is `{"candidates":["one expansion","another expansion"]}`. Reapply exactly the same locks, bans and letter limits. A standalone workflow is in `skills/backronym/SKILL.md`. The application makes no hosted model calls. Keep private material out of this comparison.

**Second, test a compact open model.** The [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) trial gave only one distinct eligible name across the five original briefs. Keep it as a comparison point. A [4B instruction model](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) is a possible quality comparison. No base model has been selected. Check license, redistribution, template and runtime compatibility. From a source checkout, `python -m pip install '.[local]'` enables the optional binding. Provide a trusted model file via `--model /path/to/model.gguf`. The current provider uses a cached CPU session, a 4,096-token context and JSON output. Measure actual memory, loading time and time to useful names. No automatic downloads exist yet.

**Third, adapt the model if needed.** Use ordinary scientific prose for continued language-model training. For example, a paper about galaxy quenching can teach relationships between star formation, gas depletion, feedback and environment. It cannot establish which mechanism a new project studies. The user's brief remains the authority. Follow domain adaptation with a smaller set of worked naming and revision instructions if needed. Low-rank fine-tuning is a candidate technique. Keep the original checkpoint for comparison and verify the compressed export. [AstroLLaMA](https://arxiv.org/abs/2309.06126) is background on astronomy domain adaptation, not a result for this task.

### Prepare the corpus

```sh
mkdir -p data
python tools/prepare_corpus.py examples/abstracts.jsonl data/corpus-example
```

Use a new output directory for each run. The sample produces three passages totaling 167 words. For real data follow the [version 316 recipe](CORPUS.md#rebuild-the-first-real-astronomy-snapshot). Follow the [third review](CORPUS.md#third-review-of-the-printed-abstracts) to set aside three additional passages. It produced 52,298 training abstracts and 5,839 reserved for validation. Only the recipe, review decisions and [counts and digests](arxiv-v316-editorial-review.json) belong in Git. Complete the source and quality review before training. See `docs/CORPUS.md` for schema, attribution and `--arxiv` behavior. The current tool admits CC0 1.0 and CC BY 4.0 with source metadata and requires author and title for attribution under CC BY. It checks the metadata supplied by the curator. Verify the underlying rights separately.

It outputs `train.jsonl`, `provenance.jsonl` and `metrics.json`. Revisions of an arXiv paper and exact normalized duplicates are collapsed. Review a sample for boilerplate, corrupted notation, subfield coverage and near duplicates. Read [arXiv's bulk access and licensing notes](https://info.arxiv.org/help/bulk_data.html). Public availability alone does not authorize every training or redistribution use. Keep large datasets, project drafts, logs with sensitive text and model artifacts out of Git.

All 58,140 retained passages and credits matched the selected rows. The [saved arXiv metadata sample](CORPUS.md#replay-the-arxiv-metadata-sample) verified abstract rendering and declared licenses for 690 papers by paper ID. Review 2206.02901v1 and [13 more byline discrepancies](CORPUS.md#review-author-boundaries) before producing a credit list. The versioned PDFs confirmed twelve additional joined entries and one repeated pair. Preserve the original metadata. The versioned PDFs showed why percent signs and correction commands need individual review. All retained credits matched the source selection again after setting aside those three records. This hosted snapshot was excluded from adapter training.

## 8. Distribution and cost

The [Skill's two-phrase example](SKILL.md#try-an-ambiguous-observation) tests whether the assistant asks which object a technique applies to before proposing a name.

[The distribution plan](ENDPOINTS.md) describes the common naming workflow. The local app and public demo are intended to share one specialized model family. The assistant plugin uses the model in the user's existing session. The [local Skill package](SKILL.md) is ready for testing with Claude Code and Codex. Both hosts discovered it in isolated profiles and loaded changed instructions after local reinstallation, including a version upgrade. It includes the reference checker and needs an existing Python 3.10+ interpreter for automatic checks. A private Linux build bundled Python. Both installed checkers matched all 49 draft checks when run directly with an empty `PATH`. Explicit activation passed in both installed hosts with a simulated provider. The [reproduction instructions](SKILL.md#verify-explicit-activation-without-a-model) include a phrase revision in Codex. Automatic selection remains unverified. No runtime is shipped. Ben approved MIT for the software and Skills. The local Claude Code directory profile passed with the packaged license. Public submission still needs Ben’s approval. The software license does not cover the astronomy corpus or third-party weights.

**The preferred release has several ways in.** GitHub holds the code, tests and documentation. PyPI distributes a lightweight package. A public Hugging Face Hub repository would distribute a standard checkpoint, tokenizer, model card and a tested quantized GGUF edition under compatible licenses. If using an adapter, provide a ready-to-run merged model where permitted. A local runner such as Ollama can use the weights independently. The application supplies the spelling checks and editing controls.

**Frontier access.** The [private web preview](../web/README.md) now separates generation and revision. OpenRouter authorization and confirmed requests happen in the browser. Ben tested an earlier version and reported weak or missing suggestions. The revised prompt and mobile page switch passed simulated tests. Headless Chromium passed at two phone widths and desktop width. A physical phone check and fresh provider replies still need owner testing. The [Python library and CLI](HOSTED.md) preview each hosted request and require approval. The local web server stays offline. Network tests use simulated replies. No provider quality claim follows from these tests.

For ordinary users the eventual goal is a single setup command followed by `backronym web`. Show the exact download size, fetch only the selected file on request, pin a revision, verify the digest and reuse the cache without network checks. Support an externally supplied file on disconnected computers. Keep manual prompt export separate and never send local inputs to a remote fallback automatically.

For visitors arriving from arXiv, offer a static landing page with examples and a clearly labeled online demo. A [Hugging Face ZeroGPU Space](https://huggingface.co/docs/hub/en/spaces-zerogpu) running Gradio is the leading hosted option if eligible. Reuse the Python engine. A remote demo processes text off device, so its privacy message must differ from the desktop app's. Prefer a visible queue and offline instructions over paid overflow. Browser-local inference through [Transformers.js and WebGPU](https://huggingface.co/docs/transformers.js/en/guides/webgpu) remains optional because the first download and device requirements can be substantial.

The working target is **zero recurring hosting cost** under available free tiers. Verify quotas, eligibility, [public storage limits](https://huggingface.co/docs/hub/en/storage-limits) and [current prices](https://huggingface.co/pricing) before launch. Training, comparison calls and any domain are separate decisions. No paid endpoint should be enabled on the strength of this document.

## 9. Next session and release criteria

**Current priority.** Bring Ben the outline, proposed claims, examples and limitations for approval. Keep training stopped and the twelve reserved cases sealed. The evidence above comes from development projects and AI readers. Keep the [remaining real-account checks](V1-CHECKS.md#remaining-verification) on the release checklist. Testing a private build does not update the hosted site.

**Scientific checks.** Start with the [matched results](V2-STAGES.md). Check whether a measurement stays linked to the right object. Count projects with a usable name separately from spelling passes, nonempty lists and short names. The earlier [paired trials](https://github.com/bacook17/backronym/pull/16) cover indirect answers and competing targets.

Wait for Ben to approve the outline before drafting any prose. Finish the paper and archive the entire project by **December 31, 2026**. The [December schedule](RELEASES.md#december-delivery-schedule) leaves January through March for the publication hold and submission only. Target the April 1, 2027 astro-ph listing. Recheck the [announcement window](RELEASES.md#arxiv-target) before submission. Follow [the repository policy](../AGENTS.md) for owner decisions and review.

**Reading order** · This handoff for intent and current state, `README.md` for commands, `docs/ROADMAP.md` for live work, `docs/BASELINE.md` and `docs/CORPUS.md` for procedures. The earlier `docs/PLAN.md` is preserved as the pre-implementation design snapshot. Its future-tense examples and launch estimates are historical.
