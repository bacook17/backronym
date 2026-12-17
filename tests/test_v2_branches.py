"""Exercise shared-prefix decoding without a native library or model."""

import ctypes
import sys
import unittest
from itertools import repeat
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backronym._branches import Parallel, require_llama

try:
    import numpy as np
except ImportError:
    np = None


class Dependencies(unittest.TestCase):
    def test_missing_or_unsupported_binding_fails_before_accessing_internals(self):
        for module in (None, SimpleNamespace(), SimpleNamespace(__version__="0.3.37")):
            with self.subTest(module=module), patch.dict(sys.modules, {"llama_cpp": module}):
                with self.assertRaisesRegex(RuntimeError, "local-v2 extra.*0.3.38"):
                    require_llama()
                with self.assertRaisesRegex(RuntimeError, "local-v2 extra"), Parallel(object(), 1):
                    self.fail("Unexpectedly opened a decoder.")

    def test_missing_numpy(self):
        fake = SimpleNamespace(__version__="0.3.38")
        with patch.dict(sys.modules, {"llama_cpp": fake, "numpy": None}):
            with self.assertRaisesRegex(RuntimeError, "local-v2 extra.*NumPy"), Parallel(object(), 1):
                self.fail("Unexpectedly opened a decoder.")

    def test_native_library_load_failures(self):
        for error in (AttributeError, OSError, RuntimeError):
            with self.subTest(error=error), patch("builtins.__import__", side_effect=error):
                with self.assertRaisesRegex(RuntimeError, "local-v2 extra"):
                    require_llama()

    def test_width_bounds(self):
        for width in (0, -1, 13, 3.0, True):
            with self.subTest(width=width), self.assertRaises(ValueError):
                Parallel(object(), width)


class Params(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in (
        "n_ctx", "n_batch", "n_seq_max", "kv_unified", "embeddings",
        "n_samplers", "n_outputs_max", "flash_attn_type",
    )]


class Model:
    model = ctx = True
    _is_recurrent = _is_hybrid = False
    _lora_adapter = lora_path = None
    lora_scale = 1.0

    def __init__(self):
        self.context_params = Params(16, 4, 1)
        self._model = self

    def n_vocab(self):
        return 10

    def n_ctx(self):
        return self.context_params.n_ctx


class Batch:
    def __init__(self, *, n_tokens, embd, n_seq_max, verbose):
        assert embd == 0 and n_seq_max == 1
        self.batch = SimpleNamespace(pos=[None] * n_tokens)
        self.close = Mock()
        self.reset()

    def reset(self):
        self.items = []

    def set_batch(self, batch, n_past, logits_all):
        self.reset()
        for i, token in enumerate(batch):
            self.batch.pos[i] = n_past + i
            self.items.append((0, token, logits_all or i == len(batch) - 1))

    def add_sequence(self, batch, seq_id, logits_all):
        token, = batch
        self.batch.pos[len(self.items)] = 0
        self.items.append((seq_id, token, logits_all))


class Context:
    def __init__(self, *, model, params, verbose):
        self.params = params
        self.ctx = self
        self.memory = True
        self.close = Mock()
        self.buffer = np.empty((params.n_batch, model.n_vocab()), np.float32)
        self.calls = []
        self.cache = {}
        model.created = self

    def n_ctx(self):
        return self.params.n_ctx

    def kv_cache_clear(self):
        self.cache.clear()

    def kv_cache_seq_cp(self, src, dest, start, end):
        assert 0 <= dest < self.params.n_seq_max and dest not in self.cache
        assert start == 0 and end == len(self.cache[src])
        self.cache[dest] = self.cache[src][start:end]

    def kv_cache_seq_rm(self, seq, start, end):
        assert start == 0 and end == -1
        del self.cache[seq]
        return True

    def decode(self, batch):
        self.calls.append(len(batch.items))
        self.buffer.fill(np.nan)  # Reuse the buffer on each call, like the native decoder.
        row = 0
        for i, (seq, token, emit) in enumerate(batch.items):
            prefix = self.cache.get(seq, ())
            assert batch.batch.pos[i] == len(prefix)
            self.cache[seq] = prefix + (token,)
            if emit:
                self.buffer[row] = sum((j + 1) * t for j, t in enumerate(self.cache[seq]))
                self.buffer[row] += np.arange(self.buffer.shape[1])
                row += 1

    def get_logits(self):
        return self.buffer.ctypes.data_as(ctypes.POINTER(ctypes.c_float))


@unittest.skipIf(np is None, "Decoding requires NumPy.")
class ParallelTests(unittest.TestCase):
    def setUp(self):
        self.model = Model()
        self.api = SimpleNamespace(
            llama_max_parallel_sequences=lambda: 64,
            LLAMA_FLASH_ATTN_TYPE_ENABLED=1,
            llama_get_causal_attn=lambda ctx: True,
            llama_n_ctx_seq=lambda ctx: ctx.params.n_ctx,
            llama_n_batch=lambda ctx: ctx.params.n_batch,
            llama_n_seq_max=lambda ctx: ctx.params.n_seq_max,
            llama_adapter_lora_p_ctypes=ctypes.POINTER(ctypes.c_void_p),
            llama_set_adapters_lora=Mock(return_value=0),
        )
        fake = SimpleNamespace(
            __version__="0.3.38", Llama=Model, llama_cpp=self.api,
            _internals=SimpleNamespace(LlamaBatch=Batch, LlamaContext=Context),
        )
        override = patch.dict(sys.modules, {"llama_cpp": fake})
        override.start()
        self.addCleanup(override.stop)

    def test_chunked_prompt_reorder_fork_and_restart(self):
        m = self.model
        m._lora_adapter = ctypes.pointer(ctypes.c_void_p(42))
        m.lora_path, m.lora_scale = "dummy", 0.75
        with Parallel(m, 3) as runner:
            ctx = m.created
            self.assertEqual((ctx.params.n_seq_max, ctx.params.kv_unified), (6, 1))
            self.assertEqual((m.context_params.n_seq_max, m.context_params.kv_unified), (1, 0))
            bound, adapters, count, scales = self.api.llama_set_adapters_lora.call_args.args
            self.assertEqual((bound, count, adapters[0].contents.value, scales[0]), (ctx, 1, 42, 0.75))
            first = runner.begin([1, 2, 3, 4, np.int32(5)])
            split = runner.step([(0, 1), (0, 2), (0, 3)])
            fork = runner.step([(2, 7), (0, 8), (2, 9)])
            final = runner.step([(1, 4), (0, 5)])
            self.assertEqual(ctx.calls, [4, 1, 3, 3, 2])
            self.assertEqual(list(ctx.cache.values()), [
                (1, 2, 3, 4, 5, 1, 8, 4), (1, 2, 3, 4, 5, 3, 7, 5),
            ])
            runner.begin([4])
            self.assertEqual(ctx.cache, {0: (4,)})
        for scores, offsets in (
            (first, [55]), (split, [61, 67, 73]), (fork, [122, 117, 136]), (final, [149, 162]),
        ):
            self.assertEqual(scores.dtype, np.float32)
            self.assertTrue(scores.flags.c_contiguous)
            np.testing.assert_array_equal(scores, np.array(offsets)[:, None] + np.arange(10))
        ctx.close.assert_called_once()
        runner._batch.close.assert_called_once()
        with self.assertRaises(RuntimeError):
            runner.begin([1])

    def test_full_width_and_identical_edges(self):
        self.model.context_params = Params(64, 12, 1)
        with Parallel(self.model, 12) as runner:
            runner.begin([4, 2])
            repeated = runner.step([(0, 3)] * 12)
            edges = [(11 - i, i % 10) for i in range(12)]
            scores = runner.step(edges)
            runner.step([(11, 8), (5, 1), (11, 0), (1, 2)])
            self.assertEqual(self.model.created.calls, [2] + [3] * 9 + [1])
            self.assertEqual(self.model.created.params.flash_attn_type, 1)
            self.assertEqual(self.model.context_params.flash_attn_type, 0)
            np.testing.assert_array_equal(repeated, np.tile(17 + np.arange(10), (12, 1)))
            expected = np.array([17 + 4 * token for _, token in edges])
            np.testing.assert_array_equal(scores, expected[:, None] + np.arange(10))
            self.assertEqual(list(self.model.created.cache.values()), [
                (4, 2, 3, 1, 8), (4, 2, 3, 5, 1), (4, 2, 3, 1, 0), (4, 2, 3, 1, 2),
            ])

    def test_capacity_counts_only_retained_cells(self):
        self.api.llama_n_ctx_seq = lambda ctx: 6
        with Parallel(self.model, 3) as runner:
            runner.begin([1, 2, 3])
            runner.step([(0, 4), (0, 5), (0, 6)])
            with self.assertRaises(ValueError):
                runner.step([(0, 3), (1, 4)])
            runner.step([(1, 7), (1, 8)])
            runner.step([(0, 9)])
            with self.assertRaises(ValueError):
                runner.step([(0, 9)])

    def test_invalid_inputs_do_not_mutate_decoder(self):
        with Parallel(self.model, 2) as runner:
            with self.assertRaises(RuntimeError):
                runner.step([(0, 1)])
            runner.begin([0])
            for prompt in ([], [-1], [10], [2.5], [False], [np.bool_(True)], repeat(1)):
                with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                    runner.begin(prompt)
            for edges in ([], [(1, 1)], [(-1, 0)], [(0, -1)], [(0, 1), (0, 10)], repeat((0, 1))):
                with self.subTest(edges=edges), self.assertRaises(ValueError):
                    runner.step(edges)
            self.assertEqual(self.model.created.cache, {0: (0,)})
            self.assertEqual(self.model.created.calls, [1])
            runner.step([(0, 1)])
        self.api.llama_set_adapters_lora.assert_not_called()

    def test_native_errors_require_restart_and_release_resources(self):
        with Parallel(self.model, 1) as runner:
            runner.begin([1])
            ctx = self.model.created
            with patch.object(ctx, "get_logits", return_value=None):
                with self.assertRaises(RuntimeError):
                    runner.step([(0, 1)])
            with self.assertRaises(RuntimeError):
                runner.step([(0, 1)])
            runner.begin([2])
            with patch.object(ctx, "kv_cache_seq_rm", return_value=False):
                with self.assertRaises(RuntimeError):
                    runner.step([(0, 1)])
        ctx.close.assert_called_once()

    def test_adapter_errors_close_context(self):
        self.model._lora_adapter = ctypes.pointer(ctypes.c_void_p(1))
        self.model.lora_scale = float("nan")
        with self.assertRaises(ValueError), Parallel(self.model, 1):
            self.fail("Invalid adapter scale.")
        self.model.created.close.assert_called_once()
        self.api.llama_set_adapters_lora.assert_not_called()
        self.model.lora_scale = 1.0
        self.api.llama_set_adapters_lora.return_value = 1
        with self.assertRaises(RuntimeError), Parallel(self.model, 1):
            self.fail("Adapter setup should fail.")
        self.model.created.close.assert_called_once()

    def test_closed_model_and_insufficient_limits(self):
        with self.assertRaises(ValueError), Parallel(self.model, 5):
            self.fail("Width exceeds batch size.")
        self.model.context_params.n_outputs_max = 1
        with self.assertRaises(ValueError), Parallel(self.model, 2):
            self.fail("Width exceeds output capacity.")
        self.model.context_params.n_outputs_max = 0
        self.api.llama_n_seq_max = lambda ctx: 1
        with self.assertRaises(ValueError), Parallel(self.model, 2):
            self.fail("Insufficient native sequence IDs.")
        self.model.created.close.assert_called_once()
        self.model.model = None
        with self.assertRaises(ValueError), Parallel(self.model, 1):
            self.fail("Model was closed.")

    def test_native_batch_limit_and_closed_context(self):
        self.api.llama_n_batch = lambda ctx: 2
        with Parallel(self.model, 2) as runner:
            runner.begin([1, 2, 3, 4, 5])
            self.assertEqual(self.model.created.calls, [2, 2, 1])
            self.model.created.ctx = None
            with self.assertRaises(RuntimeError):
                runner.step([(0, 1)])

    def test_reject_invalid_shapes_before_creating_context(self):
        for size in (0, 1.5, 2**31):
            with self.subTest(size=size), patch.object(self.model, "n_vocab", return_value=size):
                with self.assertRaises(ValueError), Parallel(self.model, 1):
                    self.fail("Invalid vocabulary size.")
        self.api.llama_max_parallel_sequences = lambda: 3
        with self.assertRaises(ValueError), Parallel(self.model, 2):
            self.fail("Insufficient IDs for two disjoint banks.")
        self.assertFalse(hasattr(self.model, "created"))
