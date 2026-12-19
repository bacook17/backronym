"""Compare all four staged routes with synthetic replies and real V1 checks."""

import json
import unittest
from functools import partial
from unittest.mock import Mock

from backronym import Request
from backronym.pipeline import STAGED, advance
from tools.staged_models import compare


REQUEST = Request("MAP", "Measure asteroid rotation periods.", max_internal=0)
ROUTES = {
    "frontier": ("frontier", "frontier", "Measuring Asteroid Rotation Periods"),
    "astronomy": ("astronomy", "frontier", "Monitoring Asteroid Spin Periods"),
    "naming": ("frontier", "writer", "Measuring Small Asteroid Periods"),
    "offline": ("astronomy", "writer", "Monitoring Small Asteroid Periods"),
}


def terms(editor):
    return [f"{editor} term {i}" for i in range(24)]


def grade(editor, title):
    return dict(id=0, faithful=True, precision=4, clarity=4, flair=2, reason=f"{editor} reviewed {title}")


class StagedModelsTest(unittest.TestCase):
    def setUp(self):
        self.tasks = []
        self.overrides = {}
        self.providers = {role: partial(self.respond, role) for role in ("frontier", "astronomy", "writer")}

    def respond(self, role, task):
        self.assertFalse(any(task is prior for _, prior in self.tasks))
        self.tasks.append((role, task))
        stage = task["stage"]
        fields = json.loads(task["messages"][1]["content"])
        if stage == "expand":
            self.assertEqual(fields, {"description": REQUEST.description})
            return self.overrides.get((role, stage), {"terms": terms(role)})
        if stage == "generate":
            self.assertEqual(fields["max_internal"], 0)
            (branch, title), = [(key, name) for key, (editor, writer, name) in ROUTES.items()
                                if role == writer and fields["optional_vocabulary"] == terms(editor)]
            return self.overrides.get((branch, stage), {"names": ["Wrong start", title, title.lower()]})
        title = fields["names"][0]["phrase"]
        self.assertEqual(fields, dict(description=REQUEST.description, names=[dict(id=0, phrase=title)]))
        branch, = [key for key, (_, _, name) in ROUTES.items() if name == title]
        return self.overrides.get((branch, stage), {"reviews": [grade(role, title)]})

    def test_shared_expansions_and_independent_drafting_and_review(self):
        rows = compare(REQUEST, **self.providers)
        self.assertEqual(rows.keys(), ROUTES.keys())
        expected = [(role, advance(REQUEST, STAGED, [])) for role in ("frontier", "astronomy")]
        for branch, (editor, writer, title) in ROUTES.items():
            replies = [{"terms": terms(editor)}, {"names": ["Wrong start", title, title.lower()]},
                       {"reviews": [grade(editor, title)]}]
            expected.append((writer, advance(REQUEST, STAGED, replies[:1])))
            expected.append((editor, advance(REQUEST, STAGED, replies[:2])))
            result = advance(REQUEST, STAGED, replies)
            self.assertEqual(result["stage"], "done")
            self.assertEqual(result["valid"], [title])
            self.assertEqual(result["suggestions"][0]["phrase"], title)
            self.assertEqual(rows[branch], dict(result=result, replies=replies, failed=None))
        self.assertCountEqual(self.tasks, expected)
        rows["frontier"]["replies"][0]["terms"].clear()
        self.assertEqual(rows["naming"]["replies"][0]["terms"], terms("frontier"))

    def test_failures_stop_only_dependent_branches_and_keep_valid_prefixes(self):
        baseline = compare(REQUEST, **self.providers)
        nested = json.loads("[" * 550 + "]" * 550)
        for source, stage, reply, affected, calls in [
            ("astronomy", "expand", None, {"astronomy", "offline"}, 6),
            ("astronomy", "expand", {"terms": nested}, {"astronomy", "offline"}, 6),
            ("naming", "generate", {"names": nested}, {"naming"}, 9),
            ("frontier", "expand", {"terms": ["x"] * 25}, {"frontier", "naming"}, 6),
            ("naming", "generate", {"names": "invalid"}, {"naming"}, 9),
            ("offline", "evaluate", {"reviews": []}, {"offline"}, 10),
        ]:
            with self.subTest(source=source, stage=stage):
                self.tasks.clear()
                self.overrides = {(source, stage): reply}
                rows = compare(REQUEST, **self.providers)
                self.assertEqual(len(self.tasks), calls)
                for branch, original in baseline.items():
                    if branch in affected:
                        length = ("expand", "generate", "evaluate").index(stage)
                        original = dict(result=None, failed=stage, replies=original["replies"][:length])
                    self.assertEqual(rows[branch], original)

    def test_unusable_grade_finishes_with_no_suggestion_as_in_v1(self):
        rating = grade("astronomy", ROUTES["offline"][2])
        rating["precision"] = 88
        self.overrides["offline", "evaluate"] = {"reviews": [rating]}
        rows = compare(REQUEST, **self.providers)
        self.assertIsNone(rows["offline"]["failed"])
        self.assertEqual(rows["offline"]["result"]["valid"], [ROUTES["offline"][2]])
        self.assertEqual(rows["offline"]["result"]["suggestions"], [])

    def test_no_eligible_titles_is_a_success_without_assessment(self):
        self.overrides["naming", "generate"] = {"names": ["Wrong start"]}
        self.overrides["offline", "generate"] = {"names": []}
        rows = compare(REQUEST, **self.providers)
        self.assertEqual(len(self.tasks), 8)
        for branch in ("naming", "offline"):
            self.assertIsNone(rows[branch]["failed"])
            self.assertEqual(len(rows[branch]["replies"]), 2)
            self.assertEqual(rows[branch]["result"]["suggestions"], [])

    def test_reused_reply_buffer_and_new_request_do_not_alter_saved_history(self):
        buffer = {}

        def respond(task):
            fields = json.loads(task["messages"][1]["content"])
            buffer.clear()
            if task["stage"] == "expand":
                buffer["terms"] = [fields["description"]]
            else:
                buffer["names"] = []
            return buffer

        providers = dict.fromkeys(self.providers, respond)
        other = Request("ICE", "Identify comet ejecta.")
        first, second = (compare(req, **providers) for req in (REQUEST, other))
        for rows, req in ((first, REQUEST), (second, other)):
            for branch in ROUTES:
                self.assertEqual(rows[branch]["replies"], [{"terms": [req.description]}, {"names": []}])

    def test_callback_exceptions_propagate_without_retry(self):
        for error in (ValueError, RecursionError):
            cancel = Mock(side_effect=error("cancelled"))
            self.providers["writer"] = cancel
            with self.assertRaisesRegex(error, "cancelled"):
                compare(REQUEST, **self.providers)
            cancel.assert_called_once()
