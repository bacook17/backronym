# BACKRONYM
**B**uilding **A**cronyms from **C**ontext and **K**eywords  
**R**everse **O**ptimization of **N**ames for **Y**ou and **M**e

*Revised product and distribution plan · 13 December 2026 · Proposed interfaces and illustrative names. No implementation or training yet.*

> The [current delivery plan](DELIVERY-PLAN.md) supersedes the schedule and experimental priorities in this historical proposal.

## The launch decision

**Ship one astronomy naming tool with two front doors.** Let people coming from arXiv try it immediately in a hosted demo. Let them run the same interface privately on a laptop with a single command. Share the model separately so others can use it in their own tools.

Use a free Hugging Face ZeroGPU Space for the demo if the publisher qualifies. Publish an ungated, compressed model download on the Hub and a lightweight Python package on PyPI. Use a static project page for examples and installation instructions so it's useful even when the demo is busy. The planned recurring hosting cost is **$0** under current free tiers. Training, developer comparisons with a frontier model, and an optional domain are separate expenses.

## What the user sees

**Target** · FRIDAY  
**Project** · A Python package that fits parametric models to radio interferometric visibilities using automatic differentiation.  
**Locked phrase** · “Radio Interferometric Data”  
**Allowed spelling** · Up to one internal letter

> **F**itting **R**adio **I**nterferometric **D**ata with **A**utodiff in P**y**thon  
> **F**ramework for **R**adio **I**nterferometric **D**ata **A**nalysis in P**y**thon

Both retain the phrase. One highlights the method and the other leaves room for a broader toolkit. Both take the Y from Python. The user can lock “Autodiff”, reject “Framework”, or tighten the rule to initials only. When a search comes up empty, offer a precise change such as “Allow the Y in Python?” and leave the choice to the user.

**The controls that matter**

- Accept a sentence, an abstract, or a paper. For a manuscript, show a short editable summary of the project's purpose, science, and methods before naming. Start with text input online and keep private PDFs on the local path.
- Lock words or phrases, optionally anchoring them to specific letters. Reject a word once to keep it out of subsequent attempts.
- Give the forcedness slider a concrete meaning. Move from initials only, through a limited number of internal letters, to any ordered subsequence. Show the selected letters. Favor word starts and adjacent chunks over scattered letters and padding.
- Return a small set of distinct names. Check the target, locks, and spelling policy in code. Preserve scientific context and avoid unsupported claims like “fast” when speed is unknown.

## Where everything lives

| Channel | What to publish | Who runs inference |
|---|---|---|
| GitHub | Source, tests, examples, release notes, corpus preparation recipe | No inference required |
| PyPI | Python API, command line, local browser interface, model downloader and validator | User's computer |
| Hugging Face Hub | Model card, license, tokenizer, merged weights, and a compact GGUF edition | Whoever downloads the weights |
| Hugging Face Space | Public Gradio demo of the same naming workflow | Hugging Face shared GPU, subject to quota |
| Static project page | Public examples, demo link or embed, download links and short software note | No inference required for the page itself |

**Separate distribution from compute.** A Hub repository serves versioned files. Publishing a model doesn't provision a dedicated endpoint. A visitor using the Space consumes shared GPU time. A package user downloads the model once and can then work disconnected. Keep the frontier model outside the public product.

### Make the install disappear

Proposed commands, subject to package naming and packaging checks:

```text
pip install backronym
backronym web
```

The first launch should show the exact download size, ask once, fetch a pinned GGUF file from the public Hub, verify its checksum, and open a local browser tab. Later launches reuse the file without checking the network. Package the interface assets locally, bind to loopback, disable analytics and public sharing, and support an explicitly supplied model path for machines with no internet. Use a prebuilt inference runtime on supported platforms. Test on clean Windows, macOS and Linux systems.

Keep the command line and Python calls thin wrappers around the same engine. A researcher should also be able to use the weights directly in llama.cpp or Ollama. A raw model runner won't enforce the application's phrase locks or spelling guarantees.

### Model releases

- Fine-tune with a license that permits sharing the intended artifacts. If using a low-rank adapter, merge it into a compatible base model for the normal user download. Keep the adapter available for developers if useful.
- Publish a standard Transformers checkpoint in safetensors format for further development and hosted GPU inference. Export a tested 4-bit GGUF for local use. Point the package to that single file, not an entire model repository.
- Publish license and provenance, example prompts, tested hardware, exact sizes, and a version matrix for package and model. Make upgrades opt-in. Keep the previous compatible revision available.

## How to offer a website without funding everyone's inference

| Option | Expected project cost | Main drawback |
|---|---:|---|
| Public shared GPU demo | $0 on an eligible free personal account | Queues, daily visitor quotas, remote processing |
| Static site with inference in the browser | $0 on free hosting with public Hub downloads | Initial download, memory and device compatibility |
| Local browser UI installed with the package | $0 in server compute | Requires installation and a one-time download |
| Dedicated small T4 Space | About $292 for 730 hours of GPU hardware alone | Bills for running time, including idle time |

[ZeroGPU](https://huggingface.co/docs/hub/en/spaces-zerogpu) currently allows up to two Gradio Spaces for a personal account in good standing with verified email and age over 30 days. Daily included GPU time is two minutes for unauthenticated visitors and five minutes for signed-in free users, shared across their ZeroGPU use. Actual requests per person depend on runtime. At ten charged GPU seconds per batch, a visitor with a full two-minute allowance could try roughly twelve batches. This is illustrative, not a measured speed.

**Keep GPU time for generation.** Draft several candidates in one short batch. Perform validation, sorting, highlighting, and filtering on CPU. Reuse candidates when the user tightens constraints. Ask for more only when needed. Keep the demo directly accessible to visitors without routing everyone through a developer token. Display where input is processed and offer local mode for unpublished research. Never silently send local input to the demo.

**Put a ceiling on spend.** Use free hardware and public storage under current terms. Avoid paid endpoints, automatic paid fallbacks and an API key shared across visitors. If demand exceeds capacity, show the queue, precomputed examples, and local install instructions. Check eligibility and quotas immediately before launch. Free public Hub storage is best-effort, and downloads are rate-limited. Keep only useful releases.

**Optional independent web app.** A static page on Cloudflare Pages or a static Hugging Face Space can load a compatible quantized ONNX model from the Hub and run Transformers.js on the visitor's GPU via WebGPU. Check compatibility before requesting the download, show progress and allow cancellation. Browser caches can be evicted. Reliable offline use is simplest through the installed package. Cloudflare Pages limits individual assets to 25 MiB, so serve model files separately.

### What “small download” means in practice

Examples from existing Qwen3 model repositories, in decimal units. These are individual weight files, excluding the application, runtime and memory overhead. Final fine-tuned exports need their own measurements.

| Model size | Desktop GGUF Q4_K_M | Browser ONNX q4f16 |
|---|---:|---:|
| 0.6B | [397 MB](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF/tree/main) | [570 MB](https://huggingface.co/onnx-community/Qwen3-0.6B-ONNX/tree/main/onnx) |
| 1.7B | [1.11 GB](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/tree/main) | [1.43 GB](https://huggingface.co/onnx-community/Qwen3-1.7B-ONNX/tree/main/onnx) |

A 1.43 GB file takes about 114 seconds on a 100 Mbit/s connection under ideal conditions. That is a substantial ask for a visitor who wants one name. A user installing a private scientific tool may happily accept it. Start with the shared demo and local package. Consider browser inference if a small model performs well enough and the queue becomes a problem.

## What to fine-tune

Use scientific prose to teach astronomical vocabulary, relationships between concepts, and the ways astronomers describe methods. Build a rights-cleared corpus spanning observations, theory, simulations, instrumentation and software. Retain context around expressions such as “visibility-domain fitting”, “spectral energy distribution” and “weak gravitational lensing”. Remove boilerplate and duplicate versions, balance subfields and preserve technical notation. Track source rights separately for training and redistribution.

1. **Set the bar.** Save the output of a strong frontier model on a short set of public or invented project briefs with locks and varying spelling rules. Keep this a developer-only expense.
2. **Adapt the language model.** Try an open-weight model around 1–2B parameters. Use continued training on astronomy text to teach domain language. Keep a copy of the original for quick checks that instruction following still works.
3. **Teach the interaction.** Provide a concise set of worked instructions for proposing and revising names under constraints. Most corpus examples can be ordinary science text. The application handles character alignment and rejects broken locks.
4. **Check the finished experience.** Reuse the same handful of briefs before and after adaptation and quantization. Check that terms make scientific sense, results are useful, and locked phrases survive edits. Test startup, speed and actual disconnected use. Pick the smallest satisfying model.

## A short software release

The arXiv note can open with the final prediction from [ACRONYM](https://arxiv.org/abs/1903.12180), then demonstrate a real target, a locked phrase, and the effect of relaxing one letter. Describe the corpus and model, show a few comparisons against the frontier baseline, report practical laptop requirements, and link directly to the demo, package, weights and source.

**Ready for release when** a visitor can get names from the demo without entering an API key, a laptop can repeat the process with networking disabled, and a busy demo leaves the author with a predictable bill.

### Operational references

[ZeroGPU eligibility and quotas](https://huggingface.co/docs/hub/en/spaces-zerogpu) · [Space prices](https://huggingface.co/docs/hub/en/spaces-overview) · [Hardware billing](https://huggingface.co/docs/hub/en/spaces-gpus) · [Embedding a Space](https://huggingface.co/docs/hub/en/spaces-embed) · [Hub storage](https://huggingface.co/docs/hub/en/storage-limits) · [Rate limits](https://huggingface.co/docs/hub/en/rate-limits) · [Cached downloads](https://huggingface.co/docs/huggingface_hub/en/guides/download) · [Ollama integration](https://huggingface.co/docs/hub/en/ollama) · [WebGPU](https://huggingface.co/docs/transformers.js/en/guides/webgpu) · [Cloudflare static pricing](https://developers.cloudflare.com/pages/functions/pricing/) · [Asset limits](https://developers.cloudflare.com/pages/platform/limits/) · [arXiv bulk data and licenses](https://info.arxiv.org/help/bulk_data.html)
