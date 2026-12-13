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
