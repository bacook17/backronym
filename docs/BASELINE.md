# Astronomy naming baseline

The five fictional requests in [examples/briefs.json](../examples/briefs.json) exercise locked phrases, banned terms, and different spelling limits. Use them to compare the heuristic, a manually queried frontier model, and a local GGUF model before and after training or quantization.

Run the comparison from the repository root with `backronym` installed in your Python environment.

## Run the heuristic

```sh
python tools/compare.py > heuristic.json
```

## Export prompts and import answers

```sh
python tools/compare.py --export-prompts prompts
```

Choose a new directory for each prompt export. Paste each `<TARGET>.prompt.txt` into a fresh conversation with your chosen model. Save the original response for each target as `<TARGET>.answers.json` in an answers directory. The requested format is a JSON object with a `candidates` array of name strings. The parser also accepts a standalone JSON array or a fenced JSON block.

```sh
python tools/compare.py --answers answers --answers-model "Model name and version" > frontier.json
```

Record the model's generation settings separately when available. The JSON report includes the original response text, including malformed responses.

## Run the same briefs with a local GGUF

Install the optional runtime with `python -m pip install '.[local]'`. Supply the path to a chat-compatible GGUF file already on your machine.

```sh
python tools/compare.py --model /path/to/model.gguf > local.json
```

The runtime reuses the most recently loaded file within the process and runs on CPU. The chat context is 4,096 tokens, including instructions, the project description, and generated text. The model temperature is 0.4 and the response limit is 896 tokens. Record the model revision, quantization and hardware with your results.

## Read the report

A run includes the heuristic by default. Combine `--answers` and `--model` to include all three sources in one report. Adding `--export-prompts` writes the prompts and runs only the sources you explicitly select with `--heuristic`, `--answers` or `--model`. To try another set of requests, pass its JSON file with `--briefs` and give each request a unique target.

For each request and source, the report shows the ordered raw proposals and their count, followed by the verified shortlist with one-based ranks and original character offsets. The engine applies the same spelling and phrase checks to all sources and shows up to five names per baseline brief. An `empty` result means the source completed and no proposal passed those checks. An `error` means a source failed, for example because an answer was missing or malformed. The script reports all briefs before exiting with status 1 when any source failed.

Elapsed time is measured per source and brief, including proposal collection and validation. The first model load counts toward the elapsed time of the request that triggers it. Manual timings cover only local file reading, parsing and validation. The comparison script makes no network calls.

Compare the raw and verified counts, then read the shortlist for scientific fit. Record any inaccurate terminology or unsupported claims alongside the names.

## First recorded run

See [the model comparison](TRIALS.md) for the saved responses and offline replay commands. The report separates `raw_count` (drafts), `eligible_count` (distinct matches before the limit) and `verified_count` (names shown). Inspect the wording of each result before judging quality.

## Compare local term extraction

To see whether the small model helps beyond the offline rules, replay the 24 fictional briefs from the repository root. The reports go into a new local directory.

```sh
mkdir -p data/replays
for set in briefs baseline/extra strict new-briefs methods
do
  python tools/compare.py --briefs "examples/$set.json" \
    --terms-replay examples/terms/qwen.json > "data/replays/${set##*/}.json"
done
```

Use `--terms-model /path/to/chat.gguf` in place of `--terms-replay examples/terms/qwen.json` for live local inference. The comparison includes the normal offline proposals in both runs. The second run shows extracted evidence, proposals under `composed` and the resulting shortlist. After an unsuccessful general attempt, a strict request with a single literal locked suffix may also trigger a focused question about the method. Replays check each prompt digest. A missing or changed prompt is an error. Timings in replay reports measure local processing only.
