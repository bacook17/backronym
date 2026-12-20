"""The guided diagnostic changes drafting only. No weights or remote services needed."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from backronym import Request, _staged_local, _subword
from backronym.local_creation import writer_prompt
from backronym.pipeline import EXPANDED, STAGED, advance
from tools import staged_models as stages


PROJECT = Request("TIDES", "Measure infrared dust emission from nearby supernovae.", max_internal=0)
TITLE = "Tracking Infrared Dust Emission from Nearby Supernovae"
GRADE = dict(id=0, faithful=True, precision=4, clarity=4, flair=1, reason="Clear")


class StagedGuidedTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.files = {k: Path(directory.name) / k for k in ("base", "astronomy", "writer", "writer_tokenizer")}
        for path in self.files.values():
            path.touch()
        self.load = self.patched(_subword.Pieces, "load")
        self.search = self.patched(_subword, "generate")
        self.local = self.patched(_staged_local, "LocalModel")
        self.structured = self.patched(stages, "local_reply")
        self.contexts = []

        def load_model(base, adapter):
            self.assertEqual((base, adapter), (self.files["base"], self.files["writer"]))
            loaded = Mock()
            model = loaded.model
            model.n_vocab.return_value = 151936
            model.metadata = {"general.architecture": "qwen3"}
            model.tokenize.side_effect = lambda data, **kwargs: list(data)
            model.detokenize.side_effect = lambda ids, **kwargs: bytes(ids)
            self.contexts.append(loaded)
            return loaded

        self.local.side_effect = load_model

    def patched(self, obj, name):
        patcher = patch.object(obj, name)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def writer(self):
        return stages.guided_writer(
            base=self.files["base"], adapter=self.files["writer"], tokenizer=self.files["writer_tokenizer"]
        )

    def test_all_terms_reach_native_search_before_normal_validation_review_and_ranking(self):
        vocabulary = {"terms": ["dust", "infrared", "dust"] + [f"term {i}" for i in range(21)]}
        self.structured.side_effect = [vocabulary, {"reviews": [GRADE]}]
        drafts = ["Wrong target", TITLE, TITLE.lower()]
        self.search.return_value = drafts
        actual = stages.offline(PROJECT, **self.files)
        self.assertEqual(actual, advance(PROJECT, STAGED, [vocabulary, {"names": drafts}, {"reviews": [GRADE]}]))
        self.assertEqual(actual["counts"]["returned"], 3)
        self.assertEqual(actual["valid"], [TITLE])
        self.assertEqual(actual["suggestions"][0]["phrase"], TITLE)
        self.load.assert_called_once_with(self.files["writer_tokenizer"])
        self.contexts[0].close.assert_called_once_with()
        prompt = writer_prompt(PROJECT, tuple(vocabulary["terms"]))
        self.search.assert_called_once_with(self.contexts[0].model, PROJECT, prompt, self.load.return_value)
        first, last = self.structured.call_args_list
        for call in (first, last):
            self.assertEqual(call.kwargs, {"base": self.files["base"], "adapter": self.files["astronomy"]})
        self.assertEqual(first.args[0], advance(PROJECT, STAGED, []))
        self.assertEqual(json.loads(last.args[0]["messages"][1]["content"]),
                         {"description": PROJECT.description, "names": [{"id": 0, "phrase": TITLE}]})

    def test_two_writing_contexts_and_no_review_for_an_empty_attempt(self):
        self.search.side_effect = [[TITLE], []]

        def reference(task):
            if task["stage"] == "expand":
                return {"terms": ["infrared"]}
            if task["stage"] == "generate":
                return {"names": []}
            return {"reviews": [GRADE]}

        astronomy = Mock(return_value={"terms": []})
        rows = stages.compare(PROJECT, frontier=reference, astronomy=astronomy, writer=self.writer())
        self.assertEqual(rows["naming"]["result"]["valid"], [TITLE])
        self.assertEqual(rows["offline"]["result"]["suggestions"], [])
        self.assertEqual(self.search.call_count, 2)
        astronomy.assert_called_once()
        self.load.assert_called_once()
        self.assertIsNot(self.contexts[0], self.contexts[1])
        for i, terms in enumerate([("infrared",), ()]):
            self.assertEqual(self.search.call_args_list[i].args[2], writer_prompt(PROJECT, terms))
            self.contexts[i].close.assert_called_once_with()

    def test_multiline_brief_and_unlimited_internal_letters(self):
        request = Request("  tides ", " Measure dust.\nObserve nearby remnants. ", max_internal=None)
        task = advance(request, STAGED, [{"terms": ["nearby remnants"]}])
        self.search.return_value = []
        self.writer()(task)
        expected = Request("TIDES", request.description.strip(), max_internal=None)
        inputs = (expected, writer_prompt(expected, ("nearby remnants",)))
        self.assertEqual(stages._writer_input(task), inputs)
        self.assertEqual(self.search.call_args.args[1:3], inputs)

    def test_only_unmodified_staged_generation_is_accepted(self):
        writer = self.writer()
        terms = [{"terms": ["dust"]}]
        tasks = [None, {}, advance(PROJECT, STAGED, []), advance(PROJECT, EXPANDED, terms),
                 advance(PROJECT, STAGED, terms + [{"names": [TITLE]}])]
        task = advance(PROJECT, STAGED, terms)
        for field in ("target", "description", "max_internal", "optional_vocabulary"):
            altered = deepcopy(task)
            data = json.loads(altered["messages"][1]["content"])
            del data[field]
            altered["messages"][1]["content"] = json.dumps(data)
            tasks.append(altered)
        for bad in tasks:
            with self.assertRaises(ValueError):
                writer(bad)
        self.local.assert_not_called()

    def test_generation_failure_closes_model_without_retry_or_backup(self):
        self.structured.return_value = {"terms": ["dust"]}
        self.search.side_effect = ValueError("Context exhausted")
        with self.assertRaisesRegex(ValueError, "Context exhausted"):
            stages.offline(PROJECT, **self.files)
        self.search.assert_called_once()
        self.structured.assert_called_once()
        self.contexts[0].close.assert_called_once_with()

    def test_reject_changed_input_and_missing_tokenizer(self):
        self.load.side_effect = ValueError("Wrong tokenizer")
        with self.assertRaisesRegex(ValueError, "Wrong tokenizer"):
            stages.offline(PROJECT, **self.files)
        self.structured.assert_not_called()
        model = Mock(metadata={"general.architecture": "qwen3"})
        model.n_vocab.return_value = 151936
        model.detokenize.return_value = b"Shorter prompt"
        self.local.side_effect = None
        self.local.return_value.model = model
        self.load.side_effect = None
        with self.assertRaisesRegex(ValueError, "changed the writing prompt"):
            self.writer()(advance(PROJECT, STAGED, [{"terms": ["dust"]}]))
        self.search.assert_not_called()
        self.local.return_value.close.assert_called_once()
