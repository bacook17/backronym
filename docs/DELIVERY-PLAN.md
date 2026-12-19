# BACKRONYM • Delivery plan

**Revised 19 December 2026.** This is the order of work. It supersedes earlier sequencing in the original plan, roadmap and handoffs. The completion target is **31 December 2026**. The intended public arXiv appearance is **1 April 2027**, subject to the announcement schedule and moderation. Hold publication until Ben approves it.

An astronomer supplies an acronym and a project description. They should get a few memorable, credible project names, see how each one spells the acronym, and understand the ranking. A fun, usable offline demo may fall short of the frontier model.

## The shared naming pipeline

1. **Specification.** Collect the target, brief or abstract, and allowance for letters inside words.
2. **Concept expansion.** Produce an explicit list of astronomy terms, synonyms, actions and short phrases from the brief. Pass it to the writer alongside the original brief. A prompt to think about synonyms on its own is the one-shot baseline.
3. **Generation.** Draft one batch of short project names. Make no automatic second attempt.
4. **Validation.** Code checks the spelling, counts internal letters, removes duplicates and scores each alignment. The intended rule permits extra content words with a penalty. Connectors can be free.
5. **Evaluation.** Compare each suggestion with the original science and judge clarity and flair. Test assigning this to a fresh reviewer separately from the writer.
6. **Ranking.** Show the best qualifying names, their contributing letters and one score, weighted 40% spelling and 60% name quality. Record an empty result honestly.

The experiment records exactly which responsibilities share a model call. Keep the intermediate vocabulary and ratings available for verification in private experiments. Keep the public interaction simple. Defer automatic repair, concept caching, phrase constraints and further work on revising existing names.

## Six decisions, in order

### 1. Choose and save V1

Compare a frontier model on matched requests using three approaches.

- **One shot** uses the current V1 instructions. The writer proposes and rates names together.
- **Two passes** produce vocabulary first, then give it to the same writer with the same rating task.
- **Three passes** use the same vocabulary, a writer that only drafts, and a separate evaluator after the spelling check. The evaluator gets only the original brief and eligible names.

Start with 120 development projects, ten for each combination of five to eight letters and zero, one or two internal letters. Include 12 real abstracts. Use the same existing V1 checker and prompts for the comparison, including the older strict zero setting. Document any change before testing the final rule. Keep personal test cases separate from the statistics.

Count how often two blinded readers agree on the same displayed name worth showing to a colleague. Also count good first suggestions, concise names, scientific mistakes, spelling losses, empty requests and extra calls. Report paired wins and losses, uncertainty and actual examples. Separate AI readings from human judgments and Codex experiments from live provider results.

**Choose multi-pass when it matches or improves on one shot.** Prefer the complete pipeline if it holds up. If only the two-pass version holds up, record who performs evaluation. Use a five-percentage-point practical margin for the probability of a useful result. Extend a close comparison once if needed. Flag a loss or unresolved result before changing direction. Save the chosen prompts, working code, Codex and Claude Code Skills, tests and example traces. Verify the saved behavior before moving on.

### 2. Test the latest models in that same pipeline

Hold V1 fixed. Substitute the latest astronomy model for vocabulary and scientific assessment and the latest naming model for writing. Compare the frontier reference, each substitution separately, and both together. The original experiments without vocabulary remain historical baselines. Verify vocabulary reaches the actual writer and preserve failure reasons at every step.

Use the existing 1,000-project development set as the target, with varied fields, instruments, software, surveys, methods, real abstracts, unusual letters and lengths through 16. Start with matched groups to measure runtime. Report five-to-eight-letter results separately. Never substitute a small pilot for the broad comparison. Keep the final twelve projects sealed until settings are fixed.

### 3. Continue fine-tuning only where it helps

If the complete local pipeline shows promise, use the observed failures to target the next training round. Train on eligible, attributed material with evaluation data held apart. Compare the updated model with its predecessor in the same complete pipeline. Stop scaling if better training scores fail to translate into more usable names. Flag a redesign or a real scheduling risk promptly.

### 4. Save the working models and finish the product

When V2 can demonstrate credible results across a range of realistic acronyms, preserve the model files, provenance, settings and verified offline installation. Finish the website, Python package and both Skills around the proven workflow. Verify real examples, privacy, cost consent, mobile and desktop behavior and a clean offline run. Keep distribution and deployment separate from development.

### 5. Review the paper outline with Ben

After the product and comparisons are ready, present the proposed outline, claims, examples and limitations. **Wait for outline approval before writing paper prose.**

### 6. Finalize the paper

Write the approved paper, verify every result against saved evidence, finish reproducibility instructions and prepare the arXiv submission materials. Check the actual submission calendar before choosing a submission date. Submit or publish only with approval.

## Verification and change control

Record the active step and flag any significant proposed departure before acting. Keep data, credentials, model files, private judgments and manuscripts out of Git. Use focused pull requests and independent review. Document changes to models, scoring rules, comparison groups or success measures.
