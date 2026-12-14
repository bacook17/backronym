# A larger direct astronomy collection

On 14 December 2026 we requested 60 months of astronomy metadata from
arXiv. The requested update dates span 1 January 2022 through
13 December 2026. Updates can include older papers. The earlier
[review](CORPUS.md#third-review-of-the-printed-abstracts) covers more
years and has metadata updates through 11 December 2026. We used its
52,298 training records as a list of eligible versions and credits.

## What we kept

The 124 saved pages contained 107,356 distinct records. The filters
excluded 55,289 by paper license and 244 for status or text quality.
Another 5,235 fell outside the reviewed training partition. We kept
**46,588 abstracts** with 9,630,493 words. They include all 761 direct
pilot training papers. Paper labels were CC BY 4.0 for 45,361 and
CC0 1.0 for 1,227.

A second pass through the two output files verified the uncompressed
digests, paired text hashes, word counts and license totals. We found
zero repeated training IDs or normalized text fingerprints and no such
matches with the 5,839 reviewed validation records. Those records
include all 83 direct pilot validation papers. We used
`split_corpus.text_fingerprint` and compared IDs without revisions.
The [wording screen](V2.md#check-project-wording-across-both-learning-tasks)
found no matches in the six public briefs, six revision controls or
six paired development cases. Such checks can miss paraphrases.

With the [pinned Qwen3 tokenizer](V2-PREFLIGHT.md#candidate-checkpoints)
we counted 14,274,774 input tokens, encoding each text separately
with special tokens enabled and no truncation. The longest passage
took 732 tokens. No text exceeded the 1,024-token pilot limit.

This collection overlaps the [January pilot](V2-DIRECT.md). Use one
source per experiment. Do not add the totals together. Collecting
passages and training the model are separate steps.

## Why use two sources?

We obtained the text directly from the
[arXiv metadata service](https://info.arxiv.org/help/bulk_data.html).
The [terms](https://info.arxiv.org/help/api/tou.html) include abstracts
in the descriptive metadata covered by CC0. We also retained the
[paper-level license screen and attribution](CORPUS.md#access-licenses-and-sharing).
The input consists of metadata only. No PDF content enters this pipeline.

The replay reads the reviewed training credit file and checks its
pinned hash. It rebuilds the text and credit from each direct response,
requiring the same paper ID, revision, normalized abstract digest,
author string, title, categories, license and notices. Only line numbers
may change. New or changed papers need a separate review. An ID seen
in multiple months is withheld even if a later version was deleted or
filtered. Duplicates within one month stop the replay. Keeping the same
training partition preserves the earlier editorial exclusions and
prevents moving validation papers into training.

## Reproduce the offline replay

Use the [pilot request procedure](V2-DIRECT.md#capture-and-scope) for
each calendar month. Cap the last month at the stated inclusive end.
We used a single connection with a minimum four-second pause after each
response and honored longer retry delays. Check the current access rules
before making any new requests. Fresh downloads will have different
digests. A complete continuation chain does not prove full coverage.

In a private directory for each month, such as `data/scale/2022-01`,
store the unchanged responses compressed as `0.xml.gz`, `1.xml.gz`
and so on. Write a JSON object to `manifest.json` with these two keys.

- `query` contains the original five string parameters, including the
  requested start and end dates. The response can echo a later start.
- `pages` is an ordered array of objects. Each has an integer `records`
  count and the lowercase `sha256` of the uncompressed XML bytes.

The combined digest covers a JSON object mapping each `YYYY-MM` to its
manifest. Serialize using Python's `json.dumps` with sorted keys and
separators `(",", ":")`, then hash the UTF-8 bytes with SHA-256.
Set `REVIEWED` to the private v316 `candidate3-splits` directory. Use
a fresh destination under ignored `data/`.

```sh
umask 077
python tools/v2_direct.py data/scale "$REVIEWED" data/scale/rebuilt \
  --from-month 2022-01 --until 2026-12-13 \
  --manifest-sha256 3aea56d3262a78da8cee046e587efb997bf30d75e9891ca540f8c35302bf54fe
```

The output contains aggregate `metrics.json`, compressed passages
in `train.jsonl.gz` and paired credits in `train.provenance.jsonl.gz`.
Keep all files private. The following digests cover uncompressed bytes.

- `train.jsonl` → `1d1bb096a76ee80ee70d4cd453c030df7420e63fd62fb50272fa3296b2a34f51`
- `train.provenance.jsonl` → `b39ebac607674baeb1d808e1fe1ff611c85dfc5782071d411323bf72f1ea9d25`
