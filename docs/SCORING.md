# Would you put this name on a paper?

Ask [the Skill](SKILL.md) to score an existing expansion and suggest revisions. Or ask it to start with a target and a brief, then score its best ideas. It uses the assistant in your session. You can change the weighting and keep the same spelling rules.

> Score and improve LENS, “Learning to Estimate Noisy Shapes.” We're training a network to estimate galaxy ellipticities from noisy shapes for weak lensing. Use initials only.

Both the draft and **L**earning **E**llipticities from **N**oisy **S**hapes score 100 for spelling. The first draft treats the noisy input as the quantity being inferred. The revised name identifies the estimate. With example ratings of 4 for precision, 4 for clarity and 1 for flair, the revision scores 90 for the name and 94 overall. The original receives no overall score.

## A provisional scale

1. **Check the constraints.** Python looks for the best legal spelling in the whole expansion. It also checks required and excluded phrases. A failure blocks the overall score. You can still see a legal spelling when only a phrase rule failed.
2. **Read the science.** The assistant or a human reviewer compares the claims to the brief. A contradiction or an unconfirmed claim blocks the overall score at every weighting. This is a judgment. The code cannot tell if the reviewer misunderstood a paper.
3. **Score the spelling.** A clean initials match scores 100. The [aligner](../src/backronym/align.py) charges 4 per internal letter, 5 plus the gap length for a jump within or into a word, and 30 per skipped content word. Connectors can be skipped for free. For a target of length *n*, the score is `round(100 × 5n / (5n + cost))`. For example, entering Python at Y costs 10 and gives FRIDAY 75. This scale halves the score at an average cost of five per letter. It measures the fit to this expansion, independent of draft order. It says nothing about whether FRIDAY itself is a memorable word.
4. **Score the name.** A reviewer supplies precision (0–4), clarity (0–4) and flair (0–2). Multiply the sum by ten. Favor specific science, natural wording and an apt turn of phrase. Point out the words behind the judgment.
5. **Combine the scores.** The default is 40% spelling and 60% name, rounded to a whole number. Set `name_weight` to any integer percentage from 0 through 100. These weights and scales are starting points. A three-point difference between two model ratings may be meaningless.

## Replay a review

With the package installed, run the command below. A researcher can supply their own judgments in [the example format](../examples/review.json). A bare `{"phrase":"…"}` requests spelling alone. Use `faithful` set to false for contradictions or null for uncertainty, with no ratings. The command reads local JSON and makes no network calls.

```sh
python -m backronym.review < examples/review.json
```

The same scoring function runs inside the bundled checker. It returns **every** row in input order, including rejected originals and repeats, so you can compare edits directly. The assistant ranks eligible revisions. The regular generation command still sorts by alignment cost plus the draft's zero-based input position, then applies the display limit.

## Two exploratory Skill runs

We gave two independent assistants the built Skill and unfamiliar fictional briefs. Both ran its Python checker. These were explicitly prompted trials, with no paid API integration or test of automatic discovery.

- **BEAM** used Bayesian inference to estimate asteroid masses from gravitational deflections. An earlier study used brightness for sizes. With “Asteroid Masses” locked and initials only, the assistant flagged “Brightness Estimates of Asteroid Masses” despite a spelling score of 100. “Bayesian Estimates of Asteroid Masses” scored 100 for spelling and 80 for the name (3, 4, 1), or 88 overall.
- **TAIL** asked for an initials-only name without locked phrases for measuring the light from tidal tails in deep optical images. The assistant suggested “Tails: Analyzing Integrated Light” and gave it 94 overall. It leaves the galaxy context implicit. A model can be generous to its own work.

These are examples of how the workflow behaves. They do not establish a scientific acceptance rate. Track how often raw drafts pass mechanical checks separately from how often a person would actually use a suggestion.
