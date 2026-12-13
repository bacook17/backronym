"""Check local chat prompts against the tokenizer used for V2 naming examples."""

from functools import partial
from hashlib import sha256

from v2 import digest


def local_tokenizer(directory):
    import transformers

    if not directory.is_dir():
        raise ValueError("Expected a trusted local tokenizer directory.")
    tokenizer = transformers.AutoTokenizer.from_pretrained(
        directory.resolve(), local_files_only=True, trust_remote_code=False, use_fast=True)
    if not tokenizer.is_fast:
        raise ValueError("A fast tokenizer is required.")
    return tokenizer, transformers.__version__


def verify(model, tokenizer, formatter, conversations, *, reserve):
    """Check the whole suite before making the first prediction."""
    rows = []
    verified = {}
    if tokenizer.eos_token_id != model.token_eos() or model.token_eos() < 0:
        raise ValueError("End token mismatch.")
    for chat in conversations:
        text = tokenizer.apply_chat_template(
            chat, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        expected = tokenizer.encode(text, add_special_tokens=False, truncation=False)
        rendered = formatter(messages=chat)
        actual = model.tokenize(rendered.prompt.encode("utf-8"),
                                add_bos=not rendered.added_special, special=True)
        if not expected or actual != expected:
            raise ValueError("Local prompt differs from the naming tokenizer.")
        if len(actual) + reserve > model.n_ctx():
            raise ValueError("Insufficient context for a complete response.")
        rows.append(actual)
        verified[digest(chat)] = rendered
    if not rows:
        raise ValueError("Missing conversations.")
    return digest(rows), verified


def match_template(model, directory, conversations, *, reserve):
    """Opt into the same template setting as the offline naming encoder."""
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter, chat_formatter_to_chat_completion_handler

    tokenizer, version = local_tokenizer(directory)
    template = model.metadata.get("tokenizer.chat_template")
    if not template:
        raise ValueError("Missing model chat template.")

    def special(token):
        return "" if token < 0 else model.detokenize([token], special=True).decode("utf-8")

    formatter = partial(Jinja2ChatFormatter(
        template=template, eos_token=special(model.token_eos()), bos_token=special(model.token_bos()),
        stop_token_ids=[model.token_eos()]), enable_thinking=False)
    fingerprint, verified = verify(model, tokenizer, formatter, conversations, reserve=reserve)
    metadata = {"transformers": version, "enable_thinking": False,
                "template_sha256": digest(tokenizer.chat_template),
                "gguf_template_sha256": digest(template),
                "backend_sha256": sha256(tokenizer.backend_tokenizer.to_str().encode()).hexdigest()}
    def checked(*, messages, **kwargs):
        return verified[digest(messages)]

    model.chat_handler = chat_formatter_to_chat_completion_handler(checked)
    return metadata, fingerprint
