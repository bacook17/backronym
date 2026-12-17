"""Verify the local preview and the website build identical provider requests."""

from dataclasses import asdict, replace
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from backronym import Request
from backronym._payload import MODELS, build_payload


BRIEF = Request(" lens ", 'Galaxy "shapes" in Hα.\nEstimate ellipticities.', (" noisy shapes ",),
                ("spectra",), max_internal=0, limit=3)
ORIGINAL = " Learning   to Estimate Noisy Shapes "


class PayloadTests(unittest.TestCase):
    def test_generation_preview_contains_only_project_data(self):
        body = json.loads(build_payload(BRIEF, MODELS[0]))
        self.assertEqual(body["model"], MODELS[0])
        self.assertEqual(body["max_tokens"], 4096)
        self.assertIs(body["stream"], False)
        self.assertEqual(body["provider"], {
            "allow_fallbacks": False, "require_parameters": True, "data_collection": "deny",
        })
        system, user = body["messages"]
        self.assertEqual(system["role"], "system")
        self.assertIn("L / E / N / S", system["content"])
        self.assertNotIn("ellipticities", system["content"])
        self.assertEqual(user["role"], "user")
        self.assertEqual(json.loads(user["content"]), {
            "target": "LENS", "description": BRIEF.description, "locks": ["noisy shapes"],
            "banned": ["spectra"], "max_internal": 0,
        })
        schema = body["response_format"]["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["schema"]["required"], ["question", "reviews"])
        self.assertNotIn("original", schema["schema"]["properties"])

    def test_revision_requires_separate_assessment_without_rewriting_original(self):
        body = json.loads(build_payload(BRIEF, MODELS[1], ORIGINAL))
        system, user = body["messages"]
        self.assertIn("Assess the unchanged original", system["content"])
        self.assertEqual(json.loads(user["content"])["original"], "Learning to Estimate Noisy Shapes")
        schema = body["response_format"]["json_schema"]["schema"]
        self.assertIn("original", schema["required"])
        original = schema["properties"]["original"]
        self.assertEqual(original["required"], ["faithful", "precision", "clarity", "flair", "reason"])
        self.assertFalse(original["additionalProperties"])

    def test_creation_explains_skipped_words_without_changing_legacy_requests(self):
        project = Request("MAP", "Measure asteroid rotation periods.", max_internal=0)
        for req, original, creation in [
            (project, None, True),
            (project, "Measuring Asteroid Periods", False),
            (replace(project, locks=("Asteroid",)), None, False),
            (replace(project, banned=("Spectra",)), None, False),
        ]:
            with self.subTest(req=req, original=original):
                system = json.loads(build_payload(req, MODELS[0], original))["messages"][0]["content"]
                self.assertEqual("Skipping content words costs points." in system, creation)
                self.assertEqual("use every content initial" in system, not creation)

    def test_previous_titles_are_optional_ordered_and_validated(self):
        model = MODELS[0]
        self.assertEqual(build_payload(BRIEF, model, previous=[]), build_payload(BRIEF, model))
        titles = [" A   previous title ", "B " + "x" * 254]
        body = json.loads(build_payload(BRIEF, model, ORIGINAL, previous=titles))
        system, user = body["messages"]
        self.assertIn("first previous title as a style reference", system["content"])
        self.assertNotIn("A previous title", system["content"])
        project = json.loads(user["content"])
        self.assertEqual(list(project)[-2:], ["original", "previous"])
        self.assertEqual(project["previous"], ["A previous title", titles[1]])
        for invalid in (None, "title", {}, [1], [" "], ["x" * 257], ["name"] * 11,
                        ["a\nb"], ["a\tb"], ["a\u202eb"], ["a\x1bb"]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                build_payload(BRIEF, model, previous=invalid)

    def test_invalid_input_cannot_be_previewed(self):
        for model in ("", None, "https://example.org", MODELS[0] + "\n", []):
            with self.subTest(model=model), self.assertRaises(ValueError):
                build_payload(BRIEF, model)
        for original in (" ", "a" * 257, "\ud800", 1):
            with self.subTest(original=original), self.assertRaises(ValueError):
                build_payload(BRIEF, MODELS[0], original)
        for changes in ({"banned": ("shapes",)}, {"target": "A?"}, {"description": " "},
                        {"observed_object": "Jupiter"}, {"max_internal": False}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                build_payload(replace(BRIEF, **changes), MODELS[0])

    def test_rejects_terminal_and_direction_controls_before_normalization(self):
        for char in ("\x1b", "\x1d", "\x7f", "\x85", "\x9b", "\u061c", "\u200e",
                     "\u2028", "\u2029", "\u202e", "\u2067", "\ufeff"):
            with self.subTest(char=char):
                for request in (replace(BRIEF, description="stars" + char),
                                replace(BRIEF, target=char + "LENS"),
                                replace(BRIEF, locks=(char + "shapes",)),
                                replace(BRIEF, banned=("galaxy" + char,))):
                    with self.assertRaises(ValueError):
                        build_payload(request, MODELS[0])
                with self.assertRaises(ValueError):
                    build_payload(BRIEF, MODELS[0], "name" + char)
        multiline = replace(BRIEF, description="Stars\n\tand planets")
        self.assertIn("Stars", build_payload(multiline, MODELS[0]))

    def test_byte_limit_includes_preamble_and_json_escaping(self):
        request = replace(BRIEF, description="a")
        size = len(build_payload(request, MODELS[0]).encode("utf-8"))
        extra = 32_000 - size
        description = "a" + "星" * (extra // 3) + "x" * (extra % 3)
        exact = build_payload(replace(BRIEF, description=description), MODELS[0])
        self.assertEqual(len(exact.encode("utf-8")), 32_000)
        with self.assertRaisesRegex(ValueError, "32,000"):
            build_payload(replace(BRIEF, description=description + "x"), MODELS[0])
        with self.assertRaisesRegex(ValueError, "32,000"):
            build_payload(replace(BRIEF, description='"' * 8000), MODELS[0])

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed for browser parity")
    def test_matches_browser_payload_bytes(self):
        # Execute the real form and payload builders with local controls and no fetch.
        script = """
const fs = require('node:fs'), vm = require('node:vm');
const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));
const bodies = inputs.map(({target,description,locks,banned,max_internal,original,previous})=>{
  const elements = {};
  const document = {
    getElementById(id) {
      return elements[id] ??= {value:'', selectedOptions:[{textContent:''}], add(){},
                               prepend(){}, append(){}, setAttribute(){}, replaceChildren(){}};
    },
    createElement(){return {prepend(){}, append(){}, setAttribute(){}, replaceChildren(){}}},
    createElementNS(){return {setAttribute(){}}}
  };
  const context = vm.createContext({
    document, location: {hash:''}, window:{addEventListener(){}}, Option:class {}, TextEncoder
  });
  for (const name of ['align','cases','router','lab'])
    vm.runInContext(fs.readFileSync(name+'.js','utf8'), context);
  context.location.hash = original ? '#review' : '#generate';
  vm.runInContext('route()', context);
  const fields = {target,brief:description,locks:locks.join(','),banned:banned.join(','),
                  budget:String(max_internal ?? ''),original:original ?? ''};
  for(const [id,value] of Object.entries(fields)) elements[id].value=value;
  context.previous = previous;
  return vm.runInContext(`Array.from(router.models.keys(), m=>router.payload(m,
    previous.length ? {...project(),previous} : project()))`,context);
});
process.stdout.write(JSON.stringify(bodies));
"""
        previous = [" A   Study of Hα ", "Another Title"]
        simple = replace(BRIEF, locks=(), banned=())
        cases = [(BRIEF, None, []), (replace(BRIEF, max_internal=None), ORIGINAL, []),
                 (Request("DART", "Detect transient radio emission."), None, []),
                 (simple, None, []), (simple, ORIGINAL, []),
                 (simple, None, previous), (simple, ORIGINAL, previous),
                 (BRIEF, None, previous), (BRIEF, ORIGINAL, previous)]
        inputs = [dict(asdict(req), original=original, previous=prior) for req, original, prior in cases]
        result = subprocess.run(
            ["node", "-e", script],
            cwd=Path(__file__).resolve().parents[1] / "web" / "public",
            input=json.dumps(inputs).encode(), capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        expected = [[build_payload(req, model, original, previous=prior) for model in MODELS]
                    for req, original, prior in cases]
        self.assertEqual(json.loads(result.stdout), expected)
