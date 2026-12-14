# Prepare an astronomy corpus

Use complete scientific passages for continued language-model training. Suitable material includes abstracts and longer sections about observations, theory, simulations, instrumentation, or astronomical software. Include enough surrounding text to show how authors use technical terms and describe their methods.

The [review collection](#candidate-after-the-second-review) has 58,140 abstracts. For further work use the [subset after checking editorial marks](#third-review-of-the-printed-abstracts), with 58,137 abstracts. Neither set has been approved for training or redistribution.

We [tested direct acquisition](V2-DIRECT.md) on 844 abstracts, then [checked 46,588 direct training passages](V2-COLLECTION.md) against the reviewed training credits. These sources overlap. Never add their totals.

## Access, licenses and sharing

Reviewed 13 December 2026. The [software license](../LICENSE) covers BACKRONYM code and documentation. Keep three separate records for source access, data reuse and any eventual model license.

**Where the text came from.** The recorded bulk source is [Cornell University’s arXiv dataset, version 316](https://www.kaggle.com/datasets/Cornell-University/arxiv/versions/316). The 1,921,797,527-byte ZIP matches the [recorded run](arxiv-v316.json) and contains a single JSON metadata file. Only the abstract field supplies training prose. The [arXiv bulk guide](https://info.arxiv.org/help/bulk_data.html) links to Kaggle. A separate OAI-PMH sample and selected versioned PDFs supported spot checks. The pipeline does not ingest PDFs. File hashes establish which bytes we have. They cannot reconstruct every past HTTP request.

**What can be shared.** Cornell’s dataset card applies [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) to the metadata. The [arXiv API terms](https://info.arxiv.org/help/api/tou.html) expressly allow storing, transforming and sharing descriptive metadata. Footnote 1 explicitly includes abstracts, titles, authors, identifiers and classification terms. The [metadata policy](https://info.arxiv.org/help/oa/metadataPolicy.html) allows commercial and noncommercial systems. These permissions do not extend to all full papers, PDFs, source files, figures or linked datasets. Check the [individual submission licenses](https://info.arxiv.org/help/license/index.html) before using any such content.

**How the files were accessed.** Kaggle [documents dataset downloads](https://github.com/Kaggle/kaggle-api/blob/main/docs/datasets.md#kaggle-datasets-download). Its [service terms](https://www.kaggle.com/terms) also limit commercial and third-party use of the service and bulk copying of content. Sections 3–5 and 9 matter here. A sanctioned download route and a CC0 metadata label answer different questions. We have no evidence of a bulk crawl of arXiv article pages. We have not established blanket permission under Kaggle’s terms to mirror the hosted archive.

**Recommended release path.** Share the preparation code, version, checksums, filtering decisions and counts. Keep the downloaded export private. Before training for release or offering a downloadable corpus, resolve the hosting terms or rebuild from [arXiv’s preferred OAI-PMH interface](https://info.arxiv.org/help/bulk_data.html) under its current terms. The legacy API limit is one connection and at most one request every three seconds across all machines. Recheck before harvesting. A new snapshot may have changed revisions, so record its date, hashes and differences before use. For a direct metadata release, preserve CC0 for the source metadata, cite Cornell and arXiv, link back to versioned records and document our edits. Consider CC0 for original collection work we control. Obtain owner approval before distribution.

**Extra protection for authors.** We retained only papers with a declared CC BY 4.0 or CC0 1.0 license. These are paper-level labels, separate from the metadata dedication. The [latest candidate](arxiv-v316-editorial-review.json) has the following counts from the split provenance files.

| Partition | CC BY 4.0 | CC0 1.0 | Total |
| --- | ---: | ---: | ---: |
| Training candidate | 50,675 | 1,623 | 52,298 |
| Validation | 5,635 | 204 | 5,839 |
| Combined | 56,310 | 1,827 | 58,137 |

Keep credits, source links, supplied notices, license links and descriptions of changes alongside the records. Resolve the [byline issues](#review-author-boundaries) before publishing credits. For any material redistributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), provide the required attribution and notices. Do not relabel someone else’s CC BY material as CC0.

**Model weights.** The [private astronomy pilot](V2-ADAPTER.md) used only 19 directly obtained training abstracts. Prefer a base model permitting redistribution and commercial reuse. Check the exact checkpoint, tokenizer and adapter or merged-weight terms, preserve required notices, and test for reproduction of source passages. Choose the most permissive compatible terms for the parts we control with Ben’s approval. Neither the software license nor the metadata dedication determines the weight license.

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

## Rebuild the first real astronomy snapshot

We used [Cornell's arXiv metadata, version 316](https://www.kaggle.com/datasets/Cornell-University/arxiv/versions/316). The archive contains metadata and abstracts. The goal is to learn the language of astrophysics from passages that connect methods, objects and measurements. The input contains no name-generation labels.

The command below records the original source. Check the [access terms](#access-licenses-and-sharing) before downloading. If the archive is already present, reuse it. The remaining commands work offline. Use fresh output paths and leave room for about 400 MB of derived files. The selector verifies the ZIP digest before reading its JSONL member directly.

```sh
d=data/astronomy-v316
mkdir -p "$d/reviewed"
test -f "$d/arxiv.zip" || curl --fail --location 'https://api.kaggle.com/v1/datasets/download/Cornell-University/arxiv?datasetVersionNumber=316' -o "$d/arxiv.zip"
python tools/select_arxiv.py "$d/arxiv.zip" "$d/reviewed/selected.jsonl" \
    --sha256 c601dfcb53835899959006fc7ccd783bac8a7102926e24388451ebef4a07985f \
    > "$d/reviewed/selection.json"
python tools/prepare_corpus.py "$d/reviewed/selected.jsonl" "$d/reviewed/prepared" --arxiv
python tools/split_corpus.py "$d/reviewed/prepared" "$d/reviewed/splits"
```

Compare the output counts and file digests to [the recorded run](arxiv-v316.json). Keep text, paper-level metadata and weights out of Git. If the download changes, investigate the difference before accepting a new checksum.

### What gets through

1. Keep records tagged with any of the six astronomy subfields or the legacy `astro-ph` category, including cross-listings. The selector uses the highest listed revision for the source URL and carries comments into the attribution field. It checks the paper's declared license even though [arXiv has a separate metadata policy](https://info.arxiv.org/help/oa/metadataPolicy.html).
2. Of 3,294,281 records, 399,696 had astronomy tags. The selector skipped 341,226 for license reasons, eight for control characters, 55 with possible withdrawal or retraction notices and 162 for other status notices. The latter include explicit administrative removals despite positive license fields, possible supersession, disputed rights and substantial text overlap. Notice detection scans titles, comments and abstracts. It can discard legitimate science and miss indirect notices.
3. Preparation removed 91 abstracts under 40 words and one exact duplicate with different credit. The first eligible record supplies attribution for the retained text. The duplicate records (2602.02586v1 and 2602.02621v1) list identical authors and licenses with different titles and comments. Review their notices before use. The remaining 58,153 abstracts contain 11,957,993 whitespace-delimited words. Of those abstracts, 56,326 list CC BY 4.0 and 1,827 list CC0 1.0.

### Keep validation separate

The splitter checks the source, digest, license, CC BY credit and line correspondence for every prepared passage. It groups identical source identities and texts that match after Unicode NFKC normalization, case folding and removal of whitespace and punctuation. Only the grouping key changes. The written abstracts retain mathematical notation. Groups are assigned using SHA-256 of the lexicographically first source identity. The default validation target is 10% of groups. With two or more groups, each side gets at least one group. A single group stays in training.

Each of `train.jsonl` and `validation.jsonl` has a corresponding `*.provenance.jsonl` file. Join with `split_line` for the new file, `train_line` for the original prepared file and `input_line` for the selected metadata. Keep validation passages out of training. Reserve a separate set of project descriptions to check whether names improve.

The resulting files contain **52,313 training abstracts** (10,761,083 words) and **5,840 validation abstracts** (1,196,910 words). A second pass over the written files verified all line numbers within each split, passage digests, word counts and attribution fields. It found zero shared arXiv paper IDs or matching normalized text fingerprints between the two sets. This does not rule out paraphrases.

### Practical size and quality checks

Using the [trial Qwen3 tokenizer](TRIALS.md#conditions-and-limits) with `llama-cpp-python==0.3.38`, the training passages total 15,911,228 tokens and validation totals 1,770,243. We counted each UTF-8 passage separately with `tokenize(text.encode(), add_bos=False, special=False)`. A 512-token cutoff would truncate 842 training and 91 validation passages. All fit individually in 1,024 tokens before adding any formatting. These measurements inform resource estimates and depend on the tokenizer.

We checked the selected metadata and raw text against the archive and verified the written passages after whitespace normalization. Keep the raw selection. In TeX, joining lines can change the scope of a percent-sign comment. An approximate search for repeated five-word sequences in the preliminary 58,313 passages flagged four pairs with high overlap. None crossed the split. The final filter removed 160 passages from that run and kept the remaining assignments. The screen can miss paraphrases and overlapping excerpts.

### Replay the arXiv metadata sample

The saved OAI page was captured on December 13, 2026. Its 1,300 records carry January 3–28, 2025 datestamps. The response echoes January 28–31 as the query window, which cannot establish the original start date. After building the candidate below, put the saved XML at `data/astronomy-v316/oai-jan.xml` and run the check offline. A fresh response includes a new timestamp and can contain updated metadata. [Query using the echoed dates](https://oaipmh.arxiv.org/oai?verb=ListRecords&metadataPrefix=arXiv&set=physics:astro-ph&from=2025-01-28&until=2025-01-31)

```sh
d=data/astronomy-v316
python tools/check_corpus_sample.py "$d/oai-jan.xml" "$d/reviewed/candidate" \
    --selection "$d/reviewed/selected.jsonl" \
    --sha256 fcf0603584752d709521450a8cb7db0d010308f0cfa8330123c6df3ed77f6a60
```

The checker reports counts only. With `--selection`, it also follows each candidate's input line back to the selected metadata and reconstructs the stored text and credit, including revision, title, authors, license and supplied comments. It stops on a mismatch. Verify the original selection before relying on this comparison. The SHA-256 of our selected file is `dd4f51c58386e59e17880f8ece857a43946705932b4885ff8b259d8b7898dde0`.

**Full credit check.** All 58,140 candidate records matched their selected rows. We also compared the selected credit fields for retained records directly with the pinned ZIP. The export preserved the supplied author strings, including long collaboration lists, after whitespace normalization. This checks that the pipeline kept what the source supplied. It cannot establish that the source names every contributor.

Keep the supplied `authors` field when reproducing the snapshot. We traced two apparent extra letters in `authors_parsed` to TeX accent commands. Compare the author list in the abstract metadata with the PDF byline at position 52 for [2205.12878v1](https://arxiv.org/abs/2205.12878v1) and metadata entry 140 (PDF author 141) for [2206.02901v1](https://arxiv.org/abs/2206.02901v1). The `u` in `\u{c}` or `\u{s}` represents a breve in the printed name. The parsed metadata shows a literal extra letter there. We preserved the original TeX and made no edits to names.

**Attribution follow-up.** For 2206.02901v1, the source omits a separator between the authors at byline positions 15 and 16. Both names appear in the retained text. The parsed metadata combines them in entry 15, which explains the offset above. Flag this record for review against the versioned PDF before generating a public credit list. The raw selection and partitions remain unchanged.

**Independent metadata sample.** Of 690 shared paper IDs, 473 abstracts matched after collapsing whitespace. The other 217 matched after applying a limited set of TeX and Unicode glyph and spacing rules to the full abstracts. All declared license URLs agreed after normalizing schemes and trailing slashes. The saved `arXiv` metadata format supplies dates without revision numbers. This page is a small, nonrandom sample and cannot establish the exact revision or the underlying reuse rights for each record.

### Editorial marks in the candidate

The screen below flagged three training records for comparison with their versioned sources. All five nonempty lines of `2606.25667v1` begin with a percent sign. Record `2110.10795v2` contains text after an inline double percent. Record `2012.07301v1` retains both alternatives in two `\replaced` commands and the argument of one `\deleted` command. These are review flags. We kept the original files intact and prepared a separate subset below.

Run this narrow check after creating the candidate splits below. It prints those three IDs and no validation IDs. Inspect the original lines because whitespace normalization removes line boundaries. Keep numerical percentages intact. This check cannot detect all editorial comments or establish the intended science.

```sh
python - <<'PYTHON'
from pathlib import Path
import json, re

root = Path("data/astronomy-v316/reviewed")
splits = {}
for split in ("train", "validation"):
    with (root / "candidate-splits" / f"{split}.provenance.jsonl").open(encoding="utf-8") as f:
        for line in f:
            splits[json.loads(line)["source"].rsplit("/", 1)[-1]] = split
with (root / "selected.jsonl").open(encoding="utf-8") as f:
    for line in f:
        row = json.loads(line)
        key, raw = row["id"], row["abstract"].strip()
        if key not in splits:
            continue
        if (all(s.lstrip().startswith("%") for s in raw.splitlines() if s.strip())
                or re.search(r"%%[ \t]*\w|\\(?:replaced|deleted)\b", raw)):
            print(key, splits[key])
PYTHON
```

### Review author boundaries

A faithful copy of the author field can still group two people together. Before producing any credit list, run this offline screen on the [third review](#third-review-of-the-printed-abstracts) files.

```sh
python tools/check_credit_boundaries.py data/astronomy-v316/reviewed/candidate3-splits
```

The tool prints only the paper ID, split, one-based entry position and reason. It splits plain author strings on commas or a standalone lowercase “and”. A possible join is a unique entry that occurs as two adjacent multiword entries in the same order on at least two other papers. A repeated pair is the same two distinct entries appearing twice in immediate succession. The check skips strings with parentheses, square brackets, colons or semicolons. It misses many cases, including the previously identified [2206.02901v1](https://arxiv.org/abs/2206.02901v1).

We found these **13 additional records** in the 58,137 retained papers. We compared the flagged author fields with the selected rows and checked each byline against the versioned PDF. The source metadata already contains the discrepancies. The output does not decide how to write anyone's name.

| What the PDF shows | Paper and entry position in the metadata |
| --- | --- |
| Two contributors separated by a comma and affiliation numbers on page 1 | 2201.08398v2 (20), 2212.11319v1 (65), 2302.12896v1 (30), 2309.08675v1 (20), 2401.12049v1 (13), 2406.10547v1 (31), 2408.11248v1 (55), 2411.19686v1 (41), 2510.23933v1 (36), 2311.03472v1 (3), 2503.15335v1 (55) |
| Two contributors separated by an affiliation number and collaboration heading on page 1 | 2102.07338v1 (22) |
| One pair on page 2, appearing twice in the metadata | 2312.16668v1 (49–50 and 51–52) |

To recheck, inspect the indicated positions in the split provenance and follow `input_line` to the source in `selected.jsonl`. Open `https://arxiv.org/pdf/<versioned-id>`, confirm the printed version and compare the names between neighboring entries. Use `pdftotext -layout -f 1 -l 2 paper.pdf -` to help locate the text. Inspect affiliations, collaboration boundaries and accents visually before deciding on any correction. Keep raw credits intact. Track any future reviewed display correction separately, with its source. Neither the texts nor the split assignments changed.

### Checks still needed

Check near duplicates, corrections, language, source revisions, notices and attribution before approving training or redistribution.

## Candidate after the second review

**Reproduce this intermediate collection to check editorial marks.** The first run above is retained to make the decisions auditable. Start with the same `selected.jsonl` file. Reapply the review decisions before deduplication, then split the candidate into new files.

```sh
d=data/astronomy-v316/reviewed
python tools/prepare_corpus.py "$d/selected.jsonl" "$d/candidate" --arxiv \
    --review-holds docs/arxiv-v316-holds.json
python tools/split_corpus.py "$d/candidate" "$d/candidate-splits"
```

Compare the [candidate counts and file hashes](arxiv-v316-candidate.json) before use. The candidate contains **58,140 abstracts** totaling 11,955,170 words. Of these, 52,301 are in the training partition and 5,839 are held out. Using the same tokenizer, the corresponding estimates are 15,907,585 and 1,769,947 tokens. The retained passages and their assignments match the original files. We rechecked line numbers, digests, source identities and normalized text overlap.

The [review file](arxiv-v316-holds.json) lists unversioned arXiv IDs. Each entry sets aside all revisions of that paper, with a reason for follow-up.

| Reason | Papers | Why they are out |
| --- | ---: | --- |
| `rights_notice` | 4 | The license field says CC BY 4.0, but the author comments contain a reservation of rights or a personal-use restriction. Confirm which version each notice covers. |
| `duplicate_credit` | 2 | The same abstract appears under different titles and comments. Check both records before choosing the attribution. |
| `overlapping_abstracts` | 8 | Four pairs have highly overlapping text. Check the relationship between the papers before selecting a representative. |

We set aside 14 records. The number of distinct abstracts fell by 13 because the original run already discarded the second copy of the identical text. These are conservative exclusions. They do not establish a license violation or an authorship problem.

A manual check also found that several titles beginning with “Correction” described calibration techniques. One paper explicitly corrected an earlier analysis. We retained these scientific passages. We kept notices about separately released datasets with their abstracts and did not download the associated datasets. A keyword describing research misconduct as a subject of study did not indicate a notice against the paper.

The program rejects invalid or repeated IDs, version suffixes, unmatched holds and non-arXiv sources among eligible records when this option is active. `review.sha256` hashes the sorted JSON mapping from canonical unversioned abstract URLs to reason codes. It identifies the decisions independently of file whitespace. The program cannot detect a missing decision in an otherwise valid file. Review changes to that mapping and compare with the recorded digest.

Final review of source terms, TeX-sensitive passages and metadata discrepancies remains open. Neither partition has been used for training.

## Third review of the printed abstracts

On 13 December 2026 we compared the three flagged inputs with each versioned arXiv page and the abstract on page one of its PDF. The HTML `citation_abstract` values match the selected records after whitespace normalization. The markup is present upstream. Generic TeX comment stripping would lose scientific text.

| Source | Evidence in this version |
| --- | --- |
| [2606.25667v1](https://arxiv.org/pdf/2606.25667v1) | The five lines starting with percent signs contain the science in braces. All five section texts and headings appear in the PDF. The template instructions do not. |
| [2110.10795v2](https://arxiv.org/pdf/2110.10795v2) | Both words after the double percent and all 53 words on subsequent lines appear in the PDF. The PDF also supplies two definite articles. |
| [2012.07301v1](https://arxiv.org/pdf/2012.07301v1) | The printed abstract uses the second argument of both replacement commands and omits the deleted word. A solar symbol was visible on the page but missing from text extraction. These choices are specific to this version. |

To repeat the check, open each ID at `https://arxiv.org/abs/<id>` and compare the metadata with the corresponding `abstract` in `selected.jsonl`. Inspect the matching version on the first page. Run `pdftotext -f 1 -l 1 paper.pdf -` on a local copy, adding `-layout` for 2012.07301v1 to preserve the line-break hyphen. Check missing symbols visually. Keep PDFs and extracted text outside Git. Do not execute embedded TeX.

We set aside the three passages under `editorial_markup` pending individual corrections with provenance. This [combined list](arxiv-v316-editorial-holds.json) includes all 14 earlier holds. From the same version 316 selection, write new files with

```sh
d=data/astronomy-v316/reviewed
python tools/prepare_corpus.py "$d/selected.jsonl" "$d/candidate3" --arxiv \
    --review-holds docs/arxiv-v316-editorial-holds.json
python tools/split_corpus.py "$d/candidate3" "$d/candidate3-splits"
python tools/check_corpus_sample.py "$d/../oai-jan.xml" "$d/candidate3" \
    --selection "$d/selected.jsonl" \
    --sha256 fcf0603584752d709521450a8cb7db0d010308f0cfa8330123c6df3ed77f6a60
```

The last command requires the [saved metadata sample](#replay-the-arxiv-metadata-sample). It checked all 58,137 retained credits against the selection. The 690 shared paper IDs still agreed on rendered text and declared license.

Compare the [counts and SHA-256 digests](arxiv-v316-editorial-review.json) with your outputs. The training partition has 52,298 abstracts and 10,757,814 words. Validation retains all 5,839 abstracts and 1,196,669 words. We compared the retained records in source order, skipping the three held IDs in the previous files. Every retained text, source, credit and partition matched. Line numbers changed where earlier rows had been removed, including references from validation back to the combined file. The remaining source, attribution and rights checks still apply.
