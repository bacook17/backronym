"""Decode branches of one shared prompt on an already loaded Llama model."""

import ctypes
import math
from contextlib import ExitStack
from itertools import islice
from numbers import Integral


_VERSION = "0.3.38"
_INSTALL = f"Install the local-v2 extra with llama-cpp-python=={_VERSION} and NumPy."
_MAX_WIDTH = 12
_GROUP_SIZE = 3


def require_llama():
    """Check the binding before using its private context and batch APIs."""
    try:
        import llama_cpp
    except (AttributeError, ImportError, OSError, RuntimeError):
        raise RuntimeError(_INSTALL) from None
    if getattr(llama_cpp, "__version__", None) != _VERSION:
        raise RuntimeError(_INSTALL)
    return llama_cpp


def _integer(value, name, low, high):
    if isinstance(value, Integral) and not isinstance(value, bool):
        value = int(value)
        if low <= value <= high:
            return value
    raise ValueError(f"Expected an integer {name} from {low} to {high}.")


def _bounded(values, limit):
    items = list(islice(values, limit + 1))
    if not 1 <= len(items) <= limit:
        raise ValueError(f"Expected 1 to {limit} items.")
    return items


def _bind_adapter(model, ctx, api):
    # The original model owns the adapter for the lifetime of both contexts.
    if model._lora_adapter is None and not model.lora_path:
        return
    scales = (ctypes.c_float * 1)(model.lora_scale)
    if not model._lora_adapter or not math.isfinite(scales[0]):
        raise ValueError("Invalid LoRA adapter or scale.")
    adapters = (api.llama_adapter_lora_p_ctypes * 1)(model._lora_adapter)
    if api.llama_set_adapters_lora(ctx.ctx, adapters, 1, scales):
        raise RuntimeError("Failed to attach LoRA adapter.")


class Parallel:
    """Use a separate KV cache for one beam search on a single thread.

    Keep the original Llama open throughout the with block. Calling begin()
    again discards the previous branches.
    """

    def __init__(self, m, width):
        self._model = m
        self._width = _integer(width, "width", 1, _MAX_WIDTH)
        self._stack = None

    def __enter__(self):
        if self._stack is not None:
            raise RuntimeError("Runner is already open.")
        binding = require_llama()
        try:
            import numpy as np
        except ImportError:
            raise RuntimeError(_INSTALL) from None

        m = self._model
        if not isinstance(m, binding.Llama) or not m.model or not m.ctx:
            raise ValueError("Expected an open Llama.")
        params = type(m.context_params).from_buffer_copy(m.context_params)
        if m._is_recurrent or m._is_hybrid or params.embeddings or params.n_samplers:
            raise ValueError("Expected an autoregressive transformer.")
        api = binding.llama_cpp
        params.n_seq_max = 2 * self._width
        params.kv_unified = True
        # Flash attention keeps identical branches stable across CPU cache positions.
        params.flash_attn_type = api.LLAMA_FLASH_ATTN_TYPE_ENABLED
        if params.n_seq_max > api.llama_max_parallel_sequences():
            raise ValueError("Insufficient sequence IDs for this beam width.")
        if min(params.n_batch, params.n_outputs_max or params.n_batch) < self._width:
            raise ValueError("Beam width exceeds the batch or output limit.")
        self._vocab = _integer(m.n_vocab(), "vocabulary size", 1, 2**31 - 1)

        with ExitStack() as stack:
            ctx = binding._internals.LlamaContext(model=m._model, params=params, verbose=False)
            stack.callback(ctx.close)
            if not ctx.ctx or not ctx.memory or not api.llama_get_causal_attn(ctx.ctx):
                raise ValueError("A causal decoder with a KV cache is required.")
            self._limit = min(m.n_ctx(), ctx.n_ctx(), api.llama_n_ctx_seq(ctx.ctx))
            self._batch_size = min(self._limit, params.n_batch, api.llama_n_batch(ctx.ctx))
            if (not 0 < self._limit < 2**31 or self._batch_size < self._width
                    or api.llama_n_seq_max(ctx.ctx) < params.n_seq_max):
                raise ValueError("Incompatible decoder limits.")
            _bind_adapter(m, ctx, api)

            # Each input token has one sequence ID even when ancestors are shared.
            batch = binding._internals.LlamaBatch(
                n_tokens=self._batch_size, embd=0, n_seq_max=1, verbose=False,
            )
            stack.callback(batch.close)
            self._ctx, self._batch = ctx, batch
            self._np = np
            self._paths = []
            self._stack = stack.pop_all()
        return self

    def __exit__(self, *exc):
        stack, self._stack = self._stack, None
        stack.close()

    def _check_open(self):
        if self._stack is None or not self._ctx.ctx or not self._model.model or not self._model.ctx:
            raise RuntimeError("Runner and model must be open.")

    def _read_logits(self, output):
        # Requested rows are packed in batch order and overwritten on the next decode.
        data = self._ctx.get_logits()
        if not data:
            raise RuntimeError("Decoder returned no logits.")
        output[:] = self._np.ctypeslib.as_array(data, shape=output.shape)

    def begin(self, prompt_ids):
        """Prefill the prompt once and return logits of shape (1, vocabulary size)."""
        self._check_open()
        prompt = [
            _integer(t, "token", 0, self._vocab - 1) for t in _bounded(prompt_ids, self._limit)
        ]
        logits = self._np.empty((1, self._vocab), dtype=self._np.float32)
        self._paths = []
        self._ctx.kv_cache_clear()
        for start in range(0, len(prompt), self._batch_size):
            chunk = prompt[start:start + self._batch_size]
            self._batch.set_batch(chunk, n_past=start, logits_all=False)
            self._ctx.decode(self._batch)
        self._read_logits(logits)
        self._prefix = self._pos = len(prompt)
        self._bank = 0
        self._paths = [frozenset()]
        return logits

    def step(self, edges):
        """Advance (parent row, token) pairs and return one logit row per edge in order."""
        self._check_open()
        if not self._paths:
            raise RuntimeError("Call begin before step or after a decoder failure.")
        pairs = [
            (_integer(p, "parent", 0, len(self._paths) - 1), _integer(t, "token", 0, self._vocab - 1))
            for p, t in _bounded(edges, self._width)
        ]
        # One unique cell per child. Count shared ancestors just once and exclude
        # cells whose last descendant is about to be pruned.
        paths = [self._paths[p] | {object()} for p, _ in pairs]
        if self._prefix + len(set().union(*paths)) > self._limit:
            raise ValueError("Beam exceeds the shared context window.")

        logits = self._np.empty((len(pairs), self._vocab), dtype=self._np.float32)
        previous = len(self._paths)
        self._paths = []  # A native failure after mutation requires a fresh begin().
        # Copy all children into disjoint IDs before dropping any parent. Parents
        # can appear multiple times and in any order.
        target = self._width - self._bank
        for i, (parent, _) in enumerate(pairs):
            self._ctx.kv_cache_seq_cp(self._bank + parent, target + i, 0, self._pos)
        for i in range(previous):
            if not self._ctx.kv_cache_seq_rm(self._bank + i, 0, -1):
                raise RuntimeError("Failed to release a parent sequence.")

        # The quantized CPU kernel changes at four rows. Smaller groups preserve
        # the arithmetic of single-token decoding.
        for start in range(0, len(pairs), _GROUP_SIZE):
            group = pairs[start:start + _GROUP_SIZE]
            self._batch.reset()
            for i, (_, token) in enumerate(group):
                self._batch.add_sequence([token], seq_id=target + start + i, logits_all=True)
                self._batch.batch.pos[i] = self._pos
            self._ctx.decode(self._batch)
            self._read_logits(logits[start:start + len(group)])
        self._bank, self._paths = target, paths
        self._pos += 1
        return logits
