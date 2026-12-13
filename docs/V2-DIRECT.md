# Direct arXiv metadata pilot

Can we prepare astronomy passages without relying on the Kaggle download?
**Yes, for a small sample.** On 13 December 2026 we requested a month of
astronomy updates directly from arXiv. Two saved responses produced 844
abstracts with versioned links and credits. These files stay private. No
paper downloads, training, licensing decision or distribution occurred.

## Capture and scope

We used the [preferred metadata interface](https://info.arxiv.org/help/bulk_data.html).
The [API terms](https://info.arxiv.org/help/api/tou.html) cover descriptive
metadata including abstracts under CC0. We also apply the existing
[paper license and attribution policy](CORPUS.md#access-licenses-and-sharing).
The extra license screen helps keep a conservative paper-level subset.
Read the current terms before any new capture. Use one connection and at most
one request per three seconds across all machines. Respect any longer wait.

We sent a GET to the following URL, saved the response bytes and followed
the single nonempty continuation token with another GET to the same endpoint,
supplying only `verb=ListRecords` and the URL-encoded `resumptionToken`.
The second response ended the chain. Keep the original request parameters
and response hashes independently. Keep pages and tokens outside Git.

```text
https://oaipmh.arxiv.org/oai?verb=ListRecords&metadataPrefix=arXivRaw&set=physics:astro-ph&from=2025-01-01&until=2025-01-31
```

The first response echoed **January 28** as the start date even though the
request used January 1. Its record datestamps spanned January 3–28. The
second page covered January 28–31. These are repository updates, which can
include older papers. The page chain alone cannot establish full coverage
of January. In particular the earlier [spot check](CORPUS.md#replay-the-arxiv-metadata-sample)
used a different metadata format. Its echoed dates also differ from many
record dates. Do not infer the original start date from that field.

## Offline replay

Use a new, private directory with the two saved XML files. These hashes
identify the exact capture. A new request can change response dates, tokens,
paper versions or access notices. Review a new capture separately.

```sh
umask 077
d=data/direct
python tools/select_oai.py 2025-01 "$d/selected.jsonl" "$d/first.xml" "$d/next.xml" \
  --sha256 6707b03bef343fde837c7ae6a6f2164365fb2d91f695a517256ac30b202aa1f1 \
  --sha256 f13bd7d0c9b525b52c52a572608f4b81e1e4048c77000eb80be36da310de407f
python tools/prepare_corpus.py "$d/selected.jsonl" "$d/prepared" --arxiv
python tools/split_corpus.py "$d/prepared" "$d/splits"
```

The reader checks trusted saved pages offline. It verifies page digests,
provider, format, month boundaries on every datestamp, continuation links,
unique identifiers and revision histories. It preserves author strings,
titles, comments and paper licenses. It ignores the separate submitter field.
It applies the same astronomy, status and license filters as the ZIP selector.
The private selection SHA-256 is
`ec9084785170ce498b7e4afd3b09831c7bbe5304adf5f02c13e55be903cd90e9`.

| Check | Count |
| --- | ---: |
| Records on the two pages | 1,300 + 301 |
| Excluded by license | 755 |
| Excluded for a withdrawal or other status marker | 2 |
| Accepted with CC BY 4.0 / CC0 1.0 paper labels | 821 / 23 |
| Training candidate / validation | 761 / 83 |
| Words after normalization | 173,599 |

An independent check matched all 844 passages and credits to the XML
and found zero differences against the corresponding reviewed records
in the older collection, including revision, authors, title, comments
and license. Fifteen abstracts needed whitespace normalization. No new
papers entered the collection. The value of this sample is an independent
source path for the same text.

## Verify the private pilot

The [pilot manifest](arxiv-direct-pilot.json) links the saved page and
selection hashes to four split file hashes. It pins 761 training candidates
(157,674 words) and 83 validation passages (15,925 words). To check an
offline replay, run the first command below. The second command measures
token lengths if you have the [local tokenizer](V2-PREFLIGHT.md#check-a-tokenizer-without-loading-weights).

```sh
python tools/v2_prose.py --direct data/direct/splits
python tools/v2_preflight.py data/preflight-tokenizer --max-length 16384 --disable-thinking \
  --prose data/direct/splits --direct
```

Use `ReviewedProse(directory, direct=True)` in Python. The reader checks
both partitions and their paired credits before exposing either partition.
It checks the four files against the manifest in Git, so the original XML
is only needed for replay. Both commands print aggregate results and hashes.
Without `--direct`, prose verification still requires the
[candidate3 files](arxiv-v316-editorial-review.json) and rejects the pilot.

Keep the two collections separate. All 844 papers already occur in the
earlier collection. Before expanding, review near-duplicates and editorial
exclusions, reconcile changes and deletions by paper ID across months
before splitting, and review a new manifest. The original Kaggle access
question remains open for that download.
