# What worked on 1,000 astronomy projects

On the first attempt, two AI readers agreed that at least one suggested
name was worth showing an astronomer on **943 of 1,000 projects** using
the Codex Skill instructions and **44 of 1,000** with the private offline
demo. Giving the offline model letters designed for the project helped.
Even then, it missed 62 of 100 projects with a known solution.

This was a private development test on 16 December 2026. Most briefs were
fictional. The assistant and readers all used Codex, which may favor similar
writing styles. These numbers cannot predict how often astronomers will
like the results or how a particular hosted model will perform.

## What each step contributed

| First attempt | Codex | Offline |
| --- | ---: | ---: |
| Finished names returned by generation | 2,296 | 2,981 |
| Names that passed spelling | 2,279 | 2,981 |
| Distinct names after validation | 2,279 | 2,981 |
| Names shown after evaluation and ranking | 2,279 | 1,600 |
| Projects with any name shown | 956 | 651 |
| Projects with a useful valid draft before review | 943 | 45 |
| Projects with a useful name on display | **943** | **44** |
| Projects where the first suggestion was useful | 919 | 32 |

The first four rows count names. The last four count projects, each out
of 1,000. A useful name requires both readers to accept **the same wording**
as written. We counted every request, including 43 empty assistant replies,
one assistant request where no draft passed spelling and one interrupted
offline generation. The offline run resumed with the next request.

The offline reviewer dropped 1,381 names. Only one project lost its last
useful draft. Improving the writer matters most. Even when the writer
offered alternatives, all drafts began with the same five words on 680
of 993 multi-draft requests, compared with 55 of 888 for Codex.

## When do the letters matter?

For 100 projects we wrote a plausible expansion with one initial per word.
Each project received its own initials and those of a project in a different
field. We kept the brief, acronym length and permitted internal letters
fixed for each pair. Neither writers nor readers saw the reference answers.
The same 100 strings appeared in each condition.

| Projects with a useful name | Own initials | Borrowed initials | Both | Own only | Borrowed only | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex | 100 | 99 | 99 | 1 | 0 | 0 |
| Offline | 38 | 8 | 3 | 35 | 5 | 57 |

The 100 borrowed-initial cases are part of the main thousand. The 100
matched cases are additional trials, counted only in the comparison.
These controls range from three to seven letters, with 58 four-letter
targets. A miss on an unfamiliar acronym cannot establish that a good
answer is impossible.

### How much did the names have to stretch?

The readers accepted a Codex suggestion on 99 of 100 projects with
borrowed initials. Only **5 of those 100** got an accepted name using
just initials and including every content word, down from **76** with
their own initials. Four projects met this standard under both assignments.

| Writer and assignment | Projects | Useful | All content initials | Up to 8 words | Both in one name |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codex, main test | 1,000 | 943 | 43 | 293 | 29 |
| Codex, own initials | 100 | 100 | 76 | 97 | 76 |
| Codex, borrowed initials | 100 | 99 | 5 | 52 | 4 |
| Offline, main test | 1,000 | 44 | 0 | 34 | 0 |
| Offline, own initials | 100 | 38 | 3 | 37 | 3 |
| Offline, borrowed initials | 100 | 8 | 0 | 6 | 0 |

Each count requires a displayed name both readers liked. The initials
check allows optional connectors such as *of*. The length check counts
hyphenated parts separately. Eight words is the upper end of the short
project names we ask the local model to write for training. Only 9 of
227 seven- or eight-letter targets got a useful Codex result that short.
At nine letters and above, an eight-word expansion needs internal letters.

We added these checks after seeing the results. They describe how a name
fits. Extra words remain valid and a compact expansion can still sound
forced. Neither check changes a score or hides an answer.

### Outcomes by length, letter choice and input

| Primary projects | Count | Useful with Codex | Useful offline |
| --- | ---: | ---: | ---: |
| 2–4 letters | 300 | 290 | 23 |
| 5–6 letters | 378 | 356 | 16 |
| 7–8 letters | 227 | 216 | 3 |
| 9–16 letters | 95 | 81 | 2 |
| Contains J, Q, X or Z | 159 | 125 | 1 |
| None of those letters | 841 | 818 | 43 |
| Real abstracts | 100 | 98 | 3 |
| Fictional projects | 900 | 845 | 41 |

Rows describe overlapping groups. The offline writer learned from 709
acronym and name pairs derived from 228 distinct project names on 60
projects. Its longest training acronym was six letters. In this test,
322 were longer and 16 of the thousand acronym strings also appeared
in training. No complete test brief matched a writing example.

## Changing just the reviewer

We sampled a fifth of each target group before generation. On these 200
projects we kept the same 460 spelling-valid Codex drafts, letter scores,
ranking formula and blind readings. The local astronomy model replaced
only the assistant's self-ratings. Both reviewers also kept a usable name
on all 20 corresponding matched controls, counted separately.

| Same Codex drafts | Assistant review | Local astronomy review |
| --- | ---: | ---: |
| Projects with a useful name on display | 189 | 188 |
| Projects with a useful first choice | 186 | 177 |
| Displayed names both readers liked | 431 | 420 |
| Displayed names neither liked | 15 | 13 |

The local reviewer removed 14 drafts. Both readers liked 11 of them,
split on one and rejected two. The first choice changed for 87 projects,
including changes to or from an empty list. Nine lost a useful first
choice and none gained one. The [larger astronomy follow-up](V2-ASTRONOMY.md#does-it-choose-better-names)
reused this sample to compare the two local reviewers on drafts from
both writers.

## Letting the writer build new words

The original offline writer chooses from a list of words. Even before
the model ranks them, that list and its spelling rules limit which names
it can write. On the 943 projects with a useful Codex result, the original
search allowed the exact wording of at least one such name on only 71.
Allowing the model to [build words from pieces](V2-CREATION.md#writing-with-subwords)
raised that count to 906. This checks whether the rules permit a name.
The model still has to find it.

We tried both methods on 48 projects from the original thousand. We
selected four from each combination of length group and internal-letter
limit before seeing those projects' offline results. This gives long
targets extra weight. Both searches used the same 709-pair writer,
project-only prompt, six paths, final spelling check and 761-paper reviewer.
Two fresh Codex readers independently judged the shuffled, combined
drafts without seeing which search produced each one.

| First attempt | Word list | Subwords |
| --- | ---: | ---: |
| Projects with no completed draft | 0 | 19 |
| Drafts that spelled the acronym | 142 of 142 | 87 of 87 |
| Names displayed | 74 | 78 |
| Projects with any name displayed | 27 | 29 |
| Projects with a useful name displayed | 5 | 9 |
| Projects with a useful first choice | 3 | 5 |
| Useful on targets of 2–6 letters | 4 of 24 | 9 of 24 |
| Useful on targets of 7–16 letters | 1 of 24 | 0 of 24 |

Seven projects gained a useful suggestion and three lost one. Both
methods succeeded on two. All nine successes with subwords came on
shorter acronyms. On longer ones, 14 of 24 requests produced no
finished draft at all. We chose the subword search for both sides of
the next writing comparison because it helped more projects overall
in this small test. The original 1,000-project results and existing
demo stay unchanged.

The comparison record has SHA-256
`e1c7c1e1c944bae74980597f537317de7f7f6093232ea51b5f4ae3f18873ccd6`.

## How to repeat the comparison

1. Fix the [creation workflow](V2-CREATION.md) and test material before
   generating. We used 75 fictional projects in each of 12 subject areas,
   spanning ten kinds of project, plus 100 licensed arXiv abstracts from
   held-out paper families. The targets were 540 familiar words or names,
   180 sky or mythology terms, 100 coined strings, 80 deliberate challenges
   and 100 borrowed initialisms. All 1,000 targets were distinct. We allowed
   zero, one or two internal letters on 332, 334 and 334 projects respectively.
   Extra content words can lower the spelling score.
2. Save the first batch of up to three finished names. Leave optional
   vocabulary hints off. Codex followed the Skill's drafting and self-rating
   instructions in 22 separate sessions of 50 requests. No session repeated
   a brief or target. The bundled checker ran afterwards. The offline writer
   used the private 709-pair Qwen3-1.7B adapter with spelling guidance.
   A separate adapter trained on 761 abstracts reviewed its names.
3. Validate with the same checker. Shuffle each project's distinct valid
   names, including those hidden by review. Give each group of 50 requests
   to two fresh Codex readers in separate sessions. Hide origin, rank,
   scores and other decisions. Allow modest imprecision but flag changed
   science, awkward language and names too generic to identify the project.
   Keep initial decisions, including disagreements. One reader reported
   transposing two responses on a matched control. Checking that correction
   separately left all project success and first-choice counts unchanged.
4. [Replay the saved results offline](V2-CREATION.md#count-saved-first-batches-offline).
   Run once per subset, retaining empty and failed requests. Pair the two
   controls by project ID. The detailed records, drafts, ratings, credits,
   model weights and source texts stay private. A checkout alone can test
   the counting code. Reproducing the observed totals needs the original
   private archive.

The shuffled request order used seed `2026121603`. The private ordered
request file has SHA-256
`3bdc015453bd9535439d83a4b7f5d7b05e316b6d48b996ab6c2ba7e54d6e37f0`.
The first-attempt archive, including both reader decisions, has SHA-256
`4df48b49ea43692ad0bb10776cbb1f18324039e9c391d5abb84078a3de44e5b8`.

Keep evaluation inputs, model answers and reader decisions out of training.
The twelve final cases remain sealed. No OpenRouter calls, model promotion,
release or deployment were part of this comparison.
