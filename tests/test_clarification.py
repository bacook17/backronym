"""Check the optional human reply without changing the original description."""

from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
import unittest

from backronym import Request, generate
from backronym.cli import main


BRIEF = ("For the hot Jupiters in our sample, we combined transit photometry "
         "with radial velocities to work out the bulk densities.")
REQ = Request("TPHJ", BRIEF, locks=("Transit Photometry", "Hot Jupiters"), max_internal=0)


class ClarificationTests(unittest.TestCase):
    def test_answer_keeps_brief_and_checks_both_lock_orders(self):
        for locks in (REQ.locks, REQ.locks[::-1]):
            request = replace(REQ, locks=locks)
            result = generate(request)
            self.assertFalse(result.candidates)
            self.assertEqual(result.clarification, "What did your team use Transit Photometry to study?")
            self.assertNotIn("Jupiters", result.message)
            answer = replace(request, observed_object="  hot   JUPITERS ")
            confirmed = generate(answer)
            self.assertEqual([c.phrase for c in confirmed.candidates], ["Transit Photometry of Hot Jupiters"])
            self.assertIn("you supplied", confirmed.message)
            self.assertIsNone(confirmed.clarification)
            self.assertEqual(generate(request), result)
            self.assertEqual(answer.description, BRIEF)

    def test_article_and_punctuation(self):
        result = generate(replace(REQ, observed_object="The hot Jupiters."))
        self.assertEqual(result.candidates[0].phrase, "Transit Photometry of Hot Jupiters")

    def test_single_measurement_with_a_count_or_determiner(self):
        for answer in ("Bulk densities of hot Jupiters.", "We measured the radii of these 12 hot Jupiters",
                       "emission from our hot Jupiters", "the six hot Jupiters"):
            with self.subTest(answer=answer):
                request = replace(REQ, locks=REQ.locks[::-1], observed_object=answer)
                self.assertEqual(generate(request).candidates[0].phrase, "Transit Photometry of Hot Jupiters")
                self.assertFalse(generate(replace(request, banned=("for", "of"))).candidates)
                self.assertFalse(generate(replace(request, target="TPHJZ")).candidates)

        jets = Request("RIPJ", "For protostellar jets we used radio interferometry.",
                       locks=("Radio Interferometry", "Protostellar Jets"), max_internal=0,
                       observed_object="knots in these protostellar jets")
        self.assertEqual(generate(jets).candidates[0].phrase, "Radio Interferometry of Protostellar Jets")

    def test_measurement_must_not_imply_a_different_or_uncertain_target(self):
        for answer in (
            "radii of brown dwarfs rather than hot Jupiters",
            "densities of hot Jupiters and brown dwarfs",
            "depths in brown dwarfs and hot Jupiters",
            "not the radii of hot Jupiters",
            "earlier estimates of the densities of hot Jupiters",
            "our collaborators measured the radii of hot Jupiters",
            "we measured the radii of no hot Jupiters",
            "densities of 0 hot Jupiters",
            "possible detections of hot Jupiters",
            "densities of hot Jupiters?",
        ):
            with self.subTest(answer=answer):
                self.assertFalse(generate(replace(REQ, observed_object=answer)).candidates)

    def test_exclusive_assignment_needs_an_edit(self):
        for allocation in (
            "only to observe horizontal branch stars and optical photometry for blue stragglers",
            "only for horizontal branch stars and optical photometry for blue stragglers",
            "for horizontal branch stars rather than blue stragglers",
            "for horizontal branch stars but not blue stragglers",
            "exclusively for horizontal branch stars, while we image blue stragglers",
        ):
            request = Request("USBS", f"We use ultraviolet spectroscopy {allocation}.",
                              locks=("Ultraviolet Spectroscopy", "Blue Stragglers"))
            self.assertIsNone(generate(request).clarification)
            self.assertFalse(generate(request).candidates)
            with self.assertRaises(ValueError):
                generate(replace(request, observed_object="blue stragglers"))

    def test_answers_must_be_whole_and_unambiguous(self):
        for reply in ("Jupiters", "not hot Jupiters", "hot Jupiters and brown dwarfs",
                      "We previously studied hot Jupiters", "yes"):
            result = generate(replace(REQ, observed_object=reply))
            self.assertFalse(result.candidates)
            self.assertIn("does not match", result.message)
            self.assertNotIn("clarification", result.payload())
        for reply in (" ", [], True, "a" * 121):
            with self.assertRaises(ValueError):
                generate(replace(REQ, observed_object=reply))

    def test_no_clarification_for_missing_or_rejected_methods(self):
        for text in ("We observe hot Jupiters.", "We reject transit photometry for hot Jupiters."):
            request = replace(REQ, description=text)
            self.assertIsNone(generate(request).clarification)
            with self.assertRaises(ValueError):
                generate(replace(request, observed_object="hot Jupiters"))

    def test_distinguish_shared_objects_from_a_second_technique(self):
        for first in ("We only use ultraviolet spectroscopy for", "We only use ultraviolet spectroscopy on",
                      "We use the ultraviolet spectroscopy only for"):
            request = Request("USBS", f"{first} horizontal branch stars and use optical photometry for blue stragglers.",
                              locks=("Ultraviolet Spectroscopy", "Blue Stragglers"))
            self.assertIsNone(generate(request).clarification)
            with self.assertRaises(ValueError):
                generate(replace(request, observed_object="blue stragglers"))
            shared = replace(request, description=f"{first} horizontal branch stars and blue stragglers.")
            self.assertTrue(generate(replace(shared, observed_object="blue stragglers")).candidates)

    def test_preserve_constraints_and_do_not_query_the_model(self):
        req = replace(REQ, observed_object="hot Jupiters")
        self.assertFalse(generate(replace(req, target="TPHJZ")).candidates)
        self.assertEqual(generate(replace(req, banned=("of",))).candidates[0].phrase,
                         "Transit Photometry for Hot Jupiters")
        self.assertFalse(generate(replace(req, banned=("of", "for"))).candidates)
        for kwargs in (dict(model_path="absent"), dict(terms_model_path="absent"), dict(answers="[]")):
            with self.assertRaisesRegex(ValueError, "offline mode"):
                generate(req, **kwargs)

    def test_cli_json(self):
        args = ["TPHJ", BRIEF, "--lock", "Transit Photometry", "--lock", "Hot Jupiters",
                "--max-internal", "0", "--json"]
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(args), 0)
        self.assertIn("clarification", json.loads(stream.getvalue()))
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(args + ["--observed-object", "Hot Jupiters"]), 0)
        payload = json.loads(stream.getvalue())
        self.assertNotIn("clarification", payload)
        self.assertEqual(payload["candidates"][0]["internal"], 0)
