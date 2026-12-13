# Does related astronomy wording help a small model spell names?

This local experiment uses the astronomy collection as a reference. It does
not train a model, call a provider or change the website. The three fictional
[briefs](../examples/vocabulary.json) were chosen for approachable targets.
For example, “Radio Imaging of Nearby Galaxies” already spells RING.

## What happened

| Target | Plain drafts | Drafts with hints | Distinct matches, plain | Distinct matches, hints |
| --- | ---: | ---: | ---: | ---: |
| RING | 2 | 4 | 0 | 0 |
| DART | 4 | 4 | 0 | 0 |
| STAR | 2 | 4 | 0 | 0 |

All three requests allowed one internal letter. The standard local prompt
asked for four names each. Both conditions produced variations of the target
word instead of usable expansions. The added terms sometimes described
different samples or phenomena. Co-occurrence alone cannot establish that
two terms are interchangeable.

Count each returned draft, including repeats. Compare at most the first four
per brief using the ordinary spelling and phrase checks, before shortlisting.
A match here would still need a science review. No draft reached that point.
One run on three short examples cannot predict the effect on other models,
including the live OpenRouter models. A useful next comparison would give
the model explicit letter positions and hold the vocabulary fixed.

## Reproduce locally

For the recorded run, use the [third reviewed split from PR #13](https://github.com/bacook17/backronym/blob/e97f3db3b3f94dde30998e2e0cd3a889e8f8b834/docs/CORPUS.md#third-review-of-the-printed-abstracts).
That revision holds out three more editorial records than the earlier
52,301-row training set. Set SPLIT to the local candidate3-splits directory
and MODEL to the local GGUF file. Check both hashes below. Run from this
experiment’s repository root in a POSIX shell with llama-cpp-python installed.

```sh
export PYTHONPATH="$PWD/src"
mkdir -p local
briefs=examples/vocabulary.json
python tools/astronomy_vocabulary.py --split "$SPLIT" --briefs "$briefs" >local/hints.json
python tools/astronomy_vocabulary.py --split "$SPLIT" --briefs "$briefs" --audit >local/evidence.json
python tools/try_vocabulary.py --briefs "$briefs" --model "$MODEL" >local/plain.jsonl
python tools/try_vocabulary.py --briefs "$briefs" --model "$MODEL" --hints local/hints.json >local/assisted.jsonl
```

Keep exports, attribution records and responses local. The split must have
metrics and matching training provenance. The retrieval script checks line
numbers and text hashes. Evidence points to one-based lines in
train.provenance.jsonl for source, credit and license review. No validation
passages are read.

Retrieval ranks training rows by overlapping one- to three-word phrases,
favoring longer matches and capitalized abbreviations in the brief. From
the best 120 rows, it selects up to eight related phrases supported by four
or more rows, with a shared term or matching initials. This is an approximate
abbreviation match. Review the source lines before treating it as a definition.
Only nonempty lists are appended as optional wording to the local prompt.
The optional broad retrieval mode is excluded from this comparison.

The recorded run used the existing Qwen3-1.7B Q4_K_M file on CPU with
llama-cpp-python 0.3.38, temperature 0, seed 42 and 350 output tokens.
These three cases followed a private test in each run. Reproduction on
different builds or hardware can vary. The retrieved lists for these three
cases were checked again separately.

- Training split of 52,298 rows, SHA-256 `75b5dd4058b4cbd3746977d8065af388c3455f261938bbcd0b7166d8542e68e6`
- Model file SHA-256 `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`
