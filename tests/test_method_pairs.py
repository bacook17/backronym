"""Check supported techniques, misleading near matches and the offline recording."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from backronym import Request, generate

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "compare_methods.py"
DATA = ROOT / "examples" / "relationships"


class MethodPairTests(unittest.TestCase):
    def replay(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True, text=True,
        )

    def test_recording_and_paired_offline_names(self):
        run = self.replay()
        self.assertEqual(run.returncode, 0, run.stderr)
        known, unseen, linked, followup = json.loads(run.stdout)
        for group in (known, unseen):
            self.assertEqual(len(group["rows"]), 12)
            for row in group["rows"]:
                with self.subTest(target=row["target"], side=row["side"]):
                    if row["side"] == "negative":
                        self.assertEqual(row["offline"], [])
                    elif group is unseen:
                        self.assertTrue(row["offline"])
                        method = row["reference"].split(" of ")[0]
                        self.assertTrue(row["offline"][0].startswith(method + " "))
        # The model sometimes copies a technique actually used by other people.
        # Keep those errors visible in the replay.
        self.assertEqual(
            {row["target"] for group in (known, unseen) for row in group["rows"]
             if row["side"] == "negative" and row["model"]},
            {"BOSS", "DTAD"},
        )
        self.assertEqual([g["counts"]["model_positive"] for g in (known, unseen)], [4, 5])

        for group, size in ((linked, 6), (followup, 4)):
            self.assertEqual(len(group["rows"]), size * 2)
            self.assertEqual(group["counts"]["offline_negative"], 0)
            self.assertEqual(group["counts"]["offline_positive"], 1)
        for group, positive, wrong in ((linked, 3, 1), (followup, 2, 0)):
            self.assertEqual(group["counts"]["linked_positive"], positive)
            self.assertEqual(group["counts"]["linked_negative"], wrong)
        self.assertEqual(
            {row["target"] for group in (linked, followup) for row in group["rows"]
             if row["side"] == "negative" and row["model"]},
            {"RAMP", "RAYS", "FIST", "DOME", "ESCC"},
        )

    def test_stronger_prompt_requires_both_method_and_subject_in_quote(self):
        recorded = json.loads((DATA / "qwen.json").read_text(encoding="utf-8"))
        reply = json.dumps({
            "method": "Radar Astrometry",
            "quote": "We use radar astrometry to measure their line-of-sight velocities.",
        })
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "replies.json"
            path.write_text(json.dumps(dict.fromkeys(recorded, reply)), encoding="utf-8")
            result = self.replay("--group", "linked", "--replay", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            group, = json.loads(result.stdout)
            row = next(r for r in group["rows"] if r["target"] == "RAMP" and r["side"] == "positive")
            self.assertEqual(row["model"], "Radar Astrometry of Minor Planets")
            self.assertIsNone(row["linked"])

    def test_replay_rejects_bad_evidence_and_missing_prompts(self):
        replies = json.loads((DATA / "qwen.json").read_text(encoding="utf-8"))
        for key, reply in replies.items():
            if "Wavelet Analysis" in reply:
                # A verbatim quote containing only part of the proposed method.
                replies[key] = json.dumps({"method": "Wavelet Analysis", "quote": "wavelet"})
            elif "Direct Imaging" in reply:
                replies[key] = json.dumps({"method": "Direct Imaging", "quote": "Use direct imaging."})
            else:
                replies[key] = "invalid json"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "replies.json"
            path.write_text(json.dumps(replies), encoding="utf-8")
            run = self.replay("--replay", path)
            self.assertEqual(run.returncode, 0, run.stderr)
            for group in json.loads(run.stdout):
                self.assertFalse(any(row["model"] for row in group["rows"]))
            path.write_text("{}", encoding="utf-8")
            missing = self.replay("--replay", path)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("Missing reply", missing.stderr)

    def test_rejected_method_is_not_a_proposal(self):
        for exclusion in (
            "We considered transmission spectroscopy but rejected it.",
            "Our study lacks data for transmission spectroscopy.",
            "We ruled out transmission spectroscopy.",
            "We considered transmission spectroscopy but ruled it out.",
        ):
            with self.subTest(exclusion=exclusion):
                request = Request(
                    "TSHJ", "We measure water absorption in hot Jupiters. " + exclusion,
                    locks=("Hot Jupiters",), max_internal=0,
                )
                self.assertFalse(generate(request).candidates)

    def test_preserves_direct_observations_and_compound_techniques(self):
        for target, brief, lock, expected in (
            ("MNG", "Map nearby galaxies and reject artifact detections.",
             "Nearby Galaxies", "Mapping Nearby Galaxies"),
            ("LSTGC", "We use line of sight tomography to study galaxy clusters.",
             "Galaxy Clusters", "Line of Sight Tomography of Galaxy Clusters"),
            ("MMSD", "Use method of moments to estimate stellar distances.",
             "Stellar Distances", "Method of Moments of Stellar Distances"),
            ("APEB", "We monitor eclipsing binaries by aperture photometry.",
             "Aperture Photometry", "Aperture Photometry of Eclipsing Binaries"),
        ):
            with self.subTest(target=target):
                result = generate(Request(target, brief, locks=(lock,), max_internal=0))
                self.assertIn(expected, [name.phrase for name in result.candidates])

    def test_previous_identification_is_not_an_observing_method(self):
        for relative in ("that had been identified", "selected"):
            request = Request(
                "IFSVS", f"We observe variable stars {relative} via integral field spectroscopy.",
                locks=("Integral Field Spectroscopy",), max_internal=0,
            )
            self.assertFalse(generate(request).candidates)

    def test_observing_context_and_explicit_rejection(self):
        lock = ("Aperture Photometry",)
        for context in ("at optical wavelengths", "throughout the survey", "with observations taken each night"):
            brief = f"We monitor eclipsing binaries using aperture photometry {context}."
            result = generate(Request("APEB", brief, locks=lock, max_internal=0))
            self.assertEqual(result.candidates[0].phrase, "Aperture Photometry of Eclipsing Binaries")
        brief = ("Use aperture photometry to monitor eclipsing binaries, "
                 "but reject aperture photometry for our final analysis.")
        self.assertFalse(generate(Request("APEB", brief, locks=lock, max_internal=0)).candidates)
        filtered = ("We monitor eclipsing binaries using aperture photometry, "
                    "but reject eclipsing binaries with incomplete phase coverage.")
        result = generate(Request("APEB", filtered, locks=lock, max_internal=0))
        self.assertEqual(result.candidates[0].phrase, "Aperture Photometry of Eclipsing Binaries")
