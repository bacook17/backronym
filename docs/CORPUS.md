# Prepare an astronomy corpus

Use complete scientific passages for continued language-model training. Suitable material includes abstracts and longer sections about observations, theory, simulations, instrumentation, or astronomical software. Include enough surrounding text to show how authors use technical terms and describe their methods.

## Run locally

Use Python 3.10 or later and a UTF-8 JSON Lines file on disk. Run from the repository root.

```sh
python tools/prepare_corpus.py examples/abstracts.jsonl data/corpus-example
```

Create the parent directory first with `mkdir -p data` if needed. The output directory must be new. For an actual corpus, replace `examples/abstracts.jsonl` with your reviewed metadata export. The bundled example contains three original CC0 test passages with fictional source URLs.

## Input records

| Field | Accepted values |
| --- | --- |
| `text` or `abstract` | A single scientific passage. `text` takes precedence when both fields are present. |
| `categories` | A space-separated string or a list of category codes, including `astro-ph` or an astronomy subfield such as `astro-ph.IM`. For other sources, assign the corresponding astronomy code when assembling the input. |
| `license` | The per-passage license. Use `CC0-1.0`, `CC-BY-4.0`, or a corresponding Creative Commons license URL such as `https://creativecommons.org/licenses/by/4.0/`. |
| `source` | An HTTP(S) URL for the original work, preferably the revision supplying the passage. |
| `title` and `authors` | Required for CC BY. `authors` can be a string or a list of names. |
| `attribution` | Additional credit and notices supplied with the work, including copyright, other credited parties, or a disclaimer notice. |

With `--arxiv`, an arXiv metadata record can use its `id` in place of `source`. The tool constructs an abstract URL from the ID and uses `abstract`, `categories`, `license`, `title`, and `authors` as supplied. If your input contains several revisions, order your preferred eligible version first and use versioned IDs or source URLs to retain that attribution detail.

Confirm that the record's license covers the supplied text and that your source permits the proposed acquisition and training use. A metadata dump can carry its own license. Populate each record with the license for the passage itself. The tool accepts CC0 1.0 and CC BY 4.0. The default arXiv submission license, missing licenses, and other license types are filtered out. Keep the provenance with any corpus redistribution so recipients have the credit and notices for CC BY passages. Track approvals and applicable terms for publishing the corpus and model artifacts as separate release decisions. [arXiv bulk data and licenses](https://info.arxiv.org/help/bulk_data.html) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Output files

- `train.jsonl` contains one `{"text": "…"}` object per accepted passage. Whitespace is collapsed to single spaces. Scientific notation, case, and punctuation are preserved.
- `provenance.jsonl` contains one attribution record for each training row. `train_line` and `input_line` are one-based. `sha256` is the digest of the normalized text as UTF-8. The record also carries the source, applicable Creative Commons license, supplied attribution, category codes, and word count.
- `metrics.json` contains accepted and skipped counts, skip reasons, the total training word count, and counts by license and astronomy category. A cross-listed passage contributes to each of its astronomy categories. The same metrics are printed to stdout.

The default minimum is 40 whitespace-delimited words per passage. Use `--min-words` to adjust it. The first accepted passage with a given normalized text or source is retained. Versioned arXiv abstract URLs for the same paper share a source identity. Assemble excerpts into one passage per source before running the tool. Input is processed one line at a time, with a digest and source key stored in memory per accepted passage. A run with zero accepted records still writes metrics and empty JSONL files.

Review the category counts and sample the results for boilerplate, near-duplicate prose, and rights metadata. Assemble a representative input across subfields before training, and keep any held-out naming evaluation material outside the corpus.
