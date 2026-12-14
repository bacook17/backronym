# Direct arXiv metadata pilot

Can we prepare astronomy passages without relying on the Kaggle download?
**Yes, for a small sample.** On 13 December 2026 we requested a month of
astronomy updates directly from arXiv. Two saved responses produced 844
abstracts with versioned links and credits. These files stay private. No
paper downloads, training, licensing decision or distribution occurred.

See the [larger direct collection](V2-COLLECTION.md) for the subsequent
monthly replay and its relationship to this pilot.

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

## Measure language prediction on the validation split

Use the existing trusted GGUF and the optional local dependency. The
[original comparison](V2-BASELINE.md#reproduction-and-limits) records the
digest of the specific quantized checkpoint used for the local baseline.
Check the file's source and expected digest independently before loading it.

```sh
python tools/v2_loss.py /path/to/trusted.gguf data/direct/splits \
  --sha256 b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897
```

The default run scores all 83 direct validation abstracts in order. Use
`--limit 2` for a smoke test on just the first two. The program checks
the model digest, both data splits and their credits. It resets the model
for each abstract, tokenizes plain UTF-8 text without special tokens or
an added beginning token, and rejects sequences longer than 1,024 tokens.
It uses the first token as context, then measures how much probability
the model assigned to each actual next token. It never generates text or
updates weights.

The report gives mean negative log probability in nats per predicted
token and its exponential, perplexity. Lower is better on the same test.
Each predicted token has equal weight. Keep the code revision and machine
details with the private report. Compare only matching data, tokenizers
and sequence boundaries. The token digest hashes one compact JSON array
of integer IDs per document, each with a final newline. Do not compare a
smoke test with a full run. An upstream checkpoint may have encountered
some papers in pretraining. A better language prediction score alone
cannot establish the quality of a proposed scientific name.

### First language baseline

On 13 December 2026 the unchanged quantized Qwen3 1.7B model completed
all **83 validation abstracts**. The token-weighted loss was **2.64024
nats per prediction**, giving a perplexity of **14.0165**. This measures
how well the existing model predicts the actual text. An astronomy
adaptation would need a comparable before-and-after measurement, plus
separate evidence that it improves names. No weights changed.

| Check | Result |
| --- | ---: |
| Input tokens | 23,638 |
| Tokens scored after omitting each first token | 23,555 |
| Longest abstract in tokens | 613 |
| Documents with identical token IDs in the upstream and local checks | 83/83 |

Run the command above at `6df5f05` without a limit. We used
llama-cpp-python 0.3.38 and NumPy 2.5.5 on an x86-64 Xeon Platinum
8573C host with a two-CPU quota. The run used two threads, a 1,024-token
context and batches and microbatches of 128. Other inference shared the
machine during the 3,887 seconds of evaluation. Do not use this elapsed
time to price a training job.

The validation file SHA-256 was
`673ff8fd4048a00a6774583056acfa5a4105c7f692d759543080467473eb3fbc`.
The combined token digest was
`86c981c9f049d5e1fb137ad605893b97f02d789cf7c5807c785ad3d3ab0567f8`.
We repeated tokenization using the [pinned upstream tokenizer](V2-PREFLIGHT.md#check-a-tokenizer-without-loading-weights)
and `encode_prose` on the validation reader in the same order. The
per-document hashes of the compact JSON arrays with final newlines
agreed on every document. Token agreement permits testing the same
inputs. Compare any full-precision adaptation against an unmodified
checkpoint at that precision before evaluating conversion effects.
