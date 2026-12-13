# Short briefs and useful alternatives

When the editor has one natural expansion, should it keep going to hit
a quota? We tried two instructions with the same four fictional projects.
Both runs produced a spelling match for every project. The second produced
shorter lists and removed a pair of names that differed by one preposition.

| Project | Original prompt | Revised prompt | Example from the revised set |
| --- | ---: | ---: | --- |
| [METEOR](../examples/hosted/METEOR.json) | 3/3 | 2/2 | Measuring Exoplanet Transit Epochs from Archival Optical Records |
| [TRACE](../examples/hosted/TRACE.json) | 3/3 | 2/2 | Trends in radio activity across cluster environments |
| [HALO](../examples/hosted/HALO.json) | 3/3 | 1/1 | Hydrogen Absorption Lines in Outflows |
| [MARS](../examples/hosted/MARS.json) | 3/3 | 2/2 | Measuring Asteroid Radii from Shadows |

Each cell shows drafts passing spelling and phrase checks divided by drafts
returned. The original name in a revision task is excluded from both counts.
METEOR here measures exoplanet transit times. These are invented briefs.

## What a person still needs to check

- **HALO** required initials only. The original run offered “Hydrogen Absorption
  Lines in Outflows” and “Hydrogen Absorption Lines from Outflows.” The new
  run kept the first. It leaves the galactic setting implicit.
- **TRACE** kept “radio activity” and excluded “feedback.” The brief asks
  about locations *within* clusters. “Across cluster environments” could
  suggest comparisons between clusters. The alternative about centers and
  edges is more concrete than the brief supports. Both pass the letter checks.
- **MARS** originally claimed to measure asteroid rotation. Both replies
  flagged it and kept the required “Measuring Asteroid” while correcting
  the measured quantity to radii. Spelling alone accepts the original.
- **METEOR** demonstrates a tradeoff. “Epochs” is concise. The alternative
  using “midpoints” states the quantity more precisely.

## Reproduce the checks

Run from a checkout with the Python package installed.

```sh
python -m unittest discover -s tests -p test_hosted_examples.py -v
```

The fixtures contain all returned titles, reasons and self-ratings.
Each prompt went to a fresh assistant session with the four projects in
the same order. The assistant saw the system and user messages plus the
expected JSON fields. It had no spelling checker, reference answers or
access to the other run. These were assistant simulations, with no
OpenRouter calls. Replaying the files checks the counts, constraints and
revision behavior. It does not regenerate the replies.

The first prompt at revision `5728582` requested three to six options.
The revised prompt asks the editor to identify the measurement, target
and method, then try equivalent wording and different sentence structures
before proposing up to five names. It explicitly allows one good answer
and gives more guidance on awarding top scores. This is still a single
request. No corpus text is sent.

The sample is too small to establish an improvement in scientific quality,
a provider success rate or the effect of any individual wording change.
The reason to remove the minimum is to avoid asking for filler. Future
comparisons should track both the pass rate and how often at least one
suggestion per project is worth keeping.

## Would an editor keep the top name?

On four fresh fictional projects, all 11 suggestions passed the spelling
and phrase checks. Two assistant reviewers would keep the top name as
written in **six of eight trials**. Looking beyond the top result brought
that to **seven of eight**. Both reviewers wanted to edit three suggestions
and keep the other eight.

| Project | Task | Trial A, ranked order | Trial B, ranked order |
| --- | --- | --- | --- |
| PLUME | Map atmospheric escape using helium spectra | Keep, edit | Edit |
| ECHO | Measure ultraviolet and optical delays in active galaxies | Keep | Keep |
| DART | Correct rotation to diameter, keep “Asteroid” | Keep | Keep |
| GLOW | Correct lens finding to shape measurement, keep “weak lensing” | Edit, keep | Keep, keep |

For GLOW, the 55-point leader repeated “Lensed” and “lensing”. Both editors
kept the 51-point alternative, “Galaxy Ellipticity Measurements for Optical
weak lensing”. The editors judged scientific fit and wording only. For
example, both kept the ECHO titles even though they take H from “wit**h**”.

Two fresh assistant sessions each answered the same four briefs in order
using the [178ae92](https://github.com/bacook17/backronym/commit/178ae925e0c0758d34cd617722e0f6ff882e80e3)
request instructions and schemas without a checker. Each project allowed
one internal letter. Only the two revision projects required phrases, so
these results cannot isolate the effect of adding a required phrase.
Both sessions flagged both misleading originals, so the checker withheld
their overall scores.
The same DART correction counted once in each trial.

Two other assistant sessions saw shuffled titles alongside their briefs
without rankings, letter markings, trial labels or original identifiers.
Each exact title appeared once per project. They agreed on every decision,
including rejecting both misleading originals. They may share biases.
These simulations used no live provider calls or astronomer evaluations.

The [saved examples](../examples/quality/reviews.json) include the project
inputs, final responses with self-ratings, and both reviewers’ decisions
and reasons keyed by exact title. The offline test command above replays
the ranking and joins each title to those judgments. It excludes original
assessments from suggestion counts.
