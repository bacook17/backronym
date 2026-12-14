"""Private CPU LoRA pilot on the CC0 papers in the direct astronomy training split."""

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from time import monotonic

from v2_prose import ReviewedProse
from v2_tokens import encode_prose, validation_metrics

REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
FILES = {
    "config.json": "1ddb5b89ebc90dcb417a45c213d818577e65976454d29385c8f6140771d95197",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
    "tokenizer_config.json": "d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101",
    "model.safetensors.index.json": "0d660e94b165eb912669a5249dff44b83188c4777a07ddb9611fb78d91b0578d",
    "model-00001-of-00002.safetensors": "169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5",
    "model-00002-of-00002.safetensors": "912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9",
}
SEED = 42
LR = 0.0001


def fingerprint(path):
    result = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def verify_snapshot(directory):
    if {p.name for p in directory.iterdir()} != FILES.keys():
        raise ValueError("Expected exactly the pinned snapshot files.")
    for name, expected in FILES.items():
        path = directory / name
        if not path.is_file() or fingerprint(path) != expected:
            raise ValueError("Model snapshot mismatch.")


def select_training(corpus, credits):
    selected = []
    with credits.open(encoding="utf-8") as stream:
        for text, line in zip(corpus.training_texts(), stream, strict=True):
            record = json.loads(line)
            if record["sha256"] != sha256(text.encode("utf-8")).hexdigest():
                raise ValueError("Credit and passage disagree.")
            if record["license"] == "CC0-1.0":
                selected.append(text)
    if not selected:
        raise ValueError("Missing CC0 training subset.")
    return selected


def mean_loss(model, ids, torch):
    # Qwen shifts labels internally. No padding or context across documents.
    tokens = torch.tensor([ids], dtype=torch.long)
    loss = model(input_ids=tokens, labels=tokens, use_cache=False).loss
    if not math.isfinite(loss.item()) or loss.item() < 0:
        raise ValueError("Invalid language loss.")
    return loss


def train(model, rows, torch):
    model.train()
    parameters = []
    for name, param in model.named_parameters():
        if param.requires_grad:
            if ".lora_" not in name or param.dtype != torch.float32:
                raise ValueError("Expected only FP32 LoRA parameters to be trainable.")
            parameters.append(param)
    count = sum(p.numel() for p in parameters)
    if not count:
        raise ValueError("No trainable parameters.")
    original = [p.detach().clone() for p in parameters]
    optimizer = torch.optim.AdamW(parameters, lr=LR, weight_decay=0.0)
    losses = []
    for step, ids in enumerate(rows, 1):
        optimizer.zero_grad(set_to_none=True)
        loss = mean_loss(model, ids, torch)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(parameters, 1.0, error_if_nonfinite=True)
        optimizer.step()
        losses.append((loss.item(), ids))
        print(f"Training step {step}/{len(rows)}", flush=True)
    if not all(torch.isfinite(p).all() for p in parameters) or all(
        torch.equal(p, old) for p, old in zip(parameters, original, strict=True)
    ):
        raise ValueError("Adapter is unchanged or nonfinite.")
    return dict(trainable=count, steps=len(rows), **validation_metrics(losses))


def save(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, allow_nan=False)


def run(snapshot, splits, output):
    os.environ["HF_HUB_OFFLINE"] = "1"
    import peft
    import torch
    import transformers

    verify_snapshot(snapshot)
    corpus = ReviewedProse(splits, direct=True)
    training = select_training(corpus, splits / "train.provenance.jsonl")
    tokenizer = transformers.AutoTokenizer.from_pretrained(snapshot, local_files_only=True)

    def encode(texts):
        return [encode_prose(t, tokenizer, max_length=1024)["input_ids"] for t in texts]

    rows = encode(training)
    held = encode(corpus.validation_texts())
    if (len(rows), sum(map(len, rows)), len(held), sum(map(len, held))) != (19, 6204, 83, 23638):
        raise ValueError("Unexpected pilot input counts.")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.manual_seed(SEED)
    start = monotonic()
    base = transformers.Qwen3ForCausalLM.from_pretrained(
        snapshot, local_files_only=True, use_safetensors=True, dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    config = peft.LoraConfig(
        r=8, lora_alpha=16, lora_dropout=0.0, target_modules=["q_proj", "v_proj"],
        layers_to_transform=[24, 25, 26, 27], bias="none", task_type="CAUSAL_LM",
    )
    model = peft.get_peft_model(base, config)
    report = dict(revision=REVISION, seed=SEED, learning_rate=LR, splits=corpus.report,
                  torch=torch.__version__, transformers=transformers.__version__, peft=peft.__version__,
                  script_sha256=fingerprint(Path(__file__)))
    save(output / "inputs.json", report)
    report["training"] = train(model, rows, torch)
    report["seconds_to_train"] = monotonic() - start
    adapter = output / "adapter"
    model.save_pretrained(adapter, safe_serialization=True, save_embedding_layers=False)
    report["adapter_sha256"] = fingerprint(adapter / "adapter_model.safetensors")
    save(output / "trained.json", report)

    # Use the serialized adapter for evaluation. The base stays frozen throughout.
    model.eval()
    with torch.no_grad():
        probe = mean_loss(model, rows[0], torch).item()
        expected = {k: p.detach().clone() for k, p in model.named_parameters() if p.requires_grad}
        base = model.unload()
        model = peft.PeftModel.from_pretrained(base, str(adapter), local_files_only=True)
        model.eval()
        restored = dict(model.named_parameters())
        if any(not torch.equal(restored[k], v) for k, v in expected.items()):
            raise ValueError("Adapter tensors changed during reload.")
        if not math.isclose(probe, mean_loss(model, rows[0], torch).item(), abs_tol=1e-6):
            raise ValueError("Saved adapter did not reproduce the training probe.")
        print("Adapter reloaded. Checking held-out passages.", flush=True)
        before, after = [], []
        with (output / "losses.jsonl").open("x", encoding="utf-8") as stream:
            for i, ids in enumerate(held, 1):
                with model.disable_adapter():
                    original = mean_loss(model, ids, torch).item()
                adapted = mean_loss(model, ids, torch).item()
                before.append((original, ids))
                after.append((adapted, ids))
                print(json.dumps(dict(row=i, tokens=len(ids)-1, base=original, adapted=adapted)),
                      file=stream, flush=True)
                print(f"Validation {i}/{len(held)} in {monotonic()-start:.1f}s", flush=True)
    report.update(base=validation_metrics(before), adapted=validation_metrics(after),
                  improved=sum(b < a for (a, _), (b, _) in zip(before, after, strict=True)),
                  seconds=monotonic() - start)
    save(output / "results.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("splits", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if Path("data").resolve() not in args.output.resolve().parents:
        parser.error("Use a new private directory under data/.")
    run(args.snapshot, args.splits, args.output)


if __name__ == "__main__":
    main()
