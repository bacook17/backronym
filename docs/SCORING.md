# Would you put this name on a paper?

Give [the Skill](SKILL.md) a target and a brief. Your assistant proposes
names and assesses the science. The checker returns a ranked list with
one score per name. When you explicitly ask to review an existing
expansion, the assistant also gives a short explanation.

> Score and improve LENS, “Learning to Estimate Noisy Shapes.” We're training a network to estimate galaxy ellipticities from noisy shapes for weak lensing. Use initials only.

The original names the noisy input as the quantity being inferred. A revision could read

> **L**earning **E**llipticities from **N**oisy **S**hapes · **94/100**
> This puts the quantity you estimate first and still names the input.

## How the checker calculates the score

The following details are for developers and reproducible tests. The Skill keeps intermediate values internal.

For [ordinary creation](V1-CONCEPTS.md), zero internal letters means every selected letter comes from a word initial. Extra words are allowed at every setting. The browser, CLI and Skill use the same spelling costs for this task.

1. **Check the constraints.** Python looks for the best legal spelling in the whole expansion. It also checks required and excluded phrases. A failure blocks the overall score.
2. **Read the science.** Make one judgment about fit to the brief. General descriptions and ordinary paraphrases can work. Reflect vagueness in precision. Exclude material mismatches and invented claims. The code cannot tell if the reviewer misunderstood a paper.
3. **Score the spelling.** A clean initials match scores 100. The [aligner](../src/backronym/align.py) charges 4 per internal letter, 5 plus the gap length for a jump within or into a word, and 5 per skipped content word for new names. The existing-name and phrase-constrained workflows retain a cost of 30 and require all content initials at zero. Connectors can be skipped for free. For a target of length *n*, the score is `round(100 × 5n / (5n + cost))`. For example, entering Python at Y costs 10 and gives FRIDAY 75. This scale halves the score at an average cost of five per letter. It measures the fit to this expansion, independent of draft order. It says nothing about whether FRIDAY itself is a memorable word.
4. **Score the name.** A reviewer supplies precision (0–4), clarity (0–4) and flair (0–2). The staged workflow uses `faithful: false` to exclude unsupported names. Zero precision alone can mean a generic but supported name. The older V2 proposals format uses zero precision for exclusion. For accepted names, multiply the sum by ten. Favor specific science, natural wording and an apt turn of phrase.
5. **Combine the scores.** The Skill uses 40% spelling and 60% name, rounded to a whole number. These weights and scales are starting points. A three-point difference between two model ratings may be meaningless.

## Replay a review

With the package installed, run the command below. A researcher can supply their own judgments in [the example format](../examples/review.json). A bare `{"phrase":"…"}` requests spelling alone. Use `faithful` set to true for a fit or false with no ratings for a mismatch. Older JSON containing null remains readable and produces no overall score. The command reads local JSON and makes no network calls.

```sh
python -m backronym.review < examples/review.json
```

The same scoring function runs inside the bundled checker. It returns **every** row in input order, including rejected originals and repeats, so you can compare edits directly. The assistant ranks eligible revisions. The regular generation command still sorts by alignment cost plus the draft's zero-based input position, then applies the display limit.

## Two exploratory Skill runs

We gave two independent assistants the built Skill and unfamiliar fictional briefs. Both ran its Python checker. These were explicitly prompted trials, with no paid API integration or test of automatic discovery.

- **BEAM** used Bayesian inference to estimate asteroid masses from gravitational deflections. An earlier study used brightness for sizes. With “Asteroid Masses” locked and initials only, the assistant flagged “Brightness Estimates of Asteroid Masses” even though the initials matched. “Bayesian Estimates of Asteroid Masses” scored 88/100.
- **TAIL** asked for an initials-only name without locked phrases for measuring the light from tidal tails in deep optical images. The assistant suggested “Tails: Analyzing Integrated Light” and gave it 94 overall. It leaves the galaxy context implicit. A model can be generous to its own work.

These are examples of how the workflow behaves. They do not establish a scientific acceptance rate. Track how often raw drafts pass mechanical checks separately from how often a person would actually use a suggestion.
