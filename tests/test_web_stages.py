"""Compare the real browser creation router with Python using simulated replies."""

from dataclasses import asdict, replace
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

from backronym import Request, hosted
from backronym._payload import MODELS
from backronym.pipeline import STAGED, advance


PROJECT = Request(" map ", '  Measure asteroid "periods" in Hα.\r\nUse Straße data. 🔭  ', max_internal=0)
TITLE = "Measuring Small Asteroid Rotation Periods"
GRADE = dict(faithful=True, precision=4, clarity=4, flair=2, reason="Describes the sample.")
TERMS = {"terms": ["  M\tA  ", "Hα"] * 11 + ["🔭" * 64, "periods"]}
DRAFTS = {"names": ["Wrong start", "Measuring\n Small Asteroid Rotation Periods", TITLE.lower(),
                    "Measuring Asteroid Periods in Straße", "Measuring Asteroid Periods in STRASSE"]}
REVIEWS = {"reviews": [dict(GRADE, id=1, faithful=False, reason="Unrelated."), dict(GRADE, id=0)]}

# Plain Node, without a DOM, third-party packages or a network-enabled fetch.
DRIVER = """
const fs = require('node:fs'), vm = require('node:vm');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = vm.createContext({TextEncoder, window:{addEventListener(){}}});
for (const name of ['align', 'router']) vm.runInContext(fs.readFileSync(name+'.js', 'utf8'), context);
const router = vm.runInContext('router', context);
const output = value => process.stdout.write(JSON.stringify(value));
"""
PIPELINE = """
function freeze(value) {
  if (!value || typeof value !== 'object') return;
  Object.freeze(value);
  Object.values(value).forEach(freeze);
}
freeze(input);
output(input.map(({project, model, replies})=>{
  try { return router.advance(model, project, replies); }
  catch (error) { return {error:router.message(error)}; }
}));
"""
SIGN_IN = """
const credential = 'sk-or-' + 'x'.repeat(24);
const response = data => {
  const chunks = [{done:true}, {value:new TextEncoder().encode(JSON.stringify(data))}];
  return {ok:true, status:200, body:{getReader:()=>({read:()=>chunks.pop()})}};
};
const answer = (content, usage) => response({choices:[{finish_reason:'stop', message:{content}}], usage});
async function signIn(send) {
  let channel;
  Object.assign(context, {
    AbortController, TextDecoder, URL, URLSearchParams, setTimeout, clearTimeout,
    crypto:require('node:crypto').webcrypto, location:{origin:'https://backronym.example'},
    btoa:value=>Buffer.from(value, 'binary').toString('base64'),
    BroadcastChannel:class { constructor(){channel=this} close(){} postMessage(){} },
    fetch:(url, init)=>url.endsWith('/auth/keys') ? response({key:credential}) : send(init)
  });
  const url = new URL(await router.prepare(()=>{}));
  await channel.onmessage({data:{state:url.searchParams.get('state'), code:'simulated'}});
  if (!router.connected()) throw Error('Simulated login failed.');
}
"""


def case(replies, project=PROJECT, model=MODELS[0]):
    return dict(project=asdict(project), model=model, replies=replies)


@unittest.skipUnless(shutil.which("node"), "Node.js is needed for browser parity")
class WebStages(unittest.TestCase):
    def browser(self, inputs, script=PIPELINE):
        result = subprocess.run(
            ["node", "-e", DRIVER + script],
            cwd=Path(__file__).resolve().parents[1] / "web" / "public",
            input=json.dumps(inputs).encode(), capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return json.loads(result.stdout)

    def test_only_ordinary_creation_is_staged(self):
        projects = [{}, {"previous": []}, {"previous": [TITLE]}, {"original": TITLE},
                    {"locks": ["asteroid"]}, {"banned": ["star"]}]
        flags = self.browser(projects, """
output(input.map(p=>[context.isStagedCreation(p), context.isUnconstrainedCreation(p)]));
""")
        self.assertEqual(flags, [[True, True]] * 2 + [[False, True]] + [[False, False]] * 3)

    def test_all_three_previews_match_sent_python_bytes_and_ids_preserve_name_order(self):
        for budget in (0, 1, None):
            project = replace(PROJECT, max_internal=budget)
            replies = [TERMS, DRAFTS, REVIEWS]
            inputs = [case(replies[:i], project, model) for model in MODELS for i in range(4)]
            pages = iter(self.browser(inputs))
            for model in MODELS:
                with self.subTest(model=model, budget=budget), patch("backronym.hosted.post_completion") as post:
                    post.side_effect = [
                        {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(r)}}]}
                        for r in replies
                    ]
                    result = hosted.run_pipeline(project, model=model, variant=STAGED, confirm=lambda *_: True)
                    self.assertEqual(post.call_count, 3)
                    for stage, sent in zip(("expand", "generate", "evaluate"), post.call_args_list):
                        page = next(pages)
                        self.assertEqual(page["stage"], stage)
                        self.assertEqual(page["body"].encode(), sent.args[0])
                    done = next(pages)
                    self.assertEqual(done["stage"], "done")
                    self.assertEqual(done["counts"], page["counts"])
                    self.assertEqual(done["counts"], dict(returned=5, passed=4, distinct=2, spellingFailures=1))
                    for key in ("returned", "passed", "distinct"):
                        self.assertEqual(result["counts"][key], done["counts"][key])
                    self.assertEqual(done["reply"], {"question": "", "reviews": [
                        dict(GRADE, phrase=TITLE),
                        dict(GRADE, phrase=DRAFTS["names"][3], faithful=False, reason="Unrelated."),
                    ]})

    def test_no_valid_titles_skips_assessment_and_respects_the_budget(self):
        replies = [{"terms": []}, {"names": ["Wrong initial", "Mapping"]}]
        none, empty, eligible = self.browser([
            case(replies), case([TERMS, {"names": []}]), case(replies, replace(PROJECT, max_internal=2)),
        ])
        for count, result in [(2, none), (0, empty)]:
            self.assertEqual(result, dict(stage="done", reply=dict(question="", reviews=[]),
                                         counts=dict(returned=count, passed=0, distinct=0, spellingFailures=count)))
        self.assertEqual(eligible["stage"], "evaluate")
        self.assertEqual(eligible["counts"]["passed"], 1)

    def test_reject_invalid_projects_terms_titles_and_assessment_ids(self):
        inputs = [case([], model="unknown"), case(None)]
        for changes in ({"target": "ß"}, {"target": "MAP\nT"}, {"description": " "},
                        {"description": "x" * 12001}, {"locks": ["dust"]}, {"banned": ["dust"]},
                        {"original": TITLE}, {"previous": [TITLE]}, {"limit": 3}, {"observed_object": "Moon"},
                        {"max_internal": True}, {"max_internal": -1}, {"max_internal": 17}):
            item = case([])
            item["project"].update(changes)
            inputs.append(item)
        for char in ("\x1b", "\x1d", "\x7f", "\x85", "\u2028", "\u2029", "\u202e", "\ufeff", "\ud800"):
            inputs.extend((case([], replace(PROJECT, description=PROJECT.description + char)),
                           case([{"terms": ["a" + char]}]), case([TERMS, {"names": [TITLE + char]}])))
        for invalid in (None, [], {}, {"terms": [], "names": []}, {"terms": [1]}, {"terms": [" "]},
                        {"terms": ["x"] * 25}, {"terms": ["🔭" * 65]}):
            inputs.append(case([invalid]))
        for invalid in (None, {"names": TITLE}, {"names": [None]}, {"names": [""]}, {"names": [TITLE] * 6},
                        {"names": ["x" * 257]}, {"names": [TITLE], "reviews": []}):
            inputs.append(case([TERMS, invalid]))
        one, two = REVIEWS["reviews"]
        for invalid in (None, [], {"reviews": [one]}, dict(REVIEWS, question=""),
                        {"reviews": [one, two, one]}, {"reviews": [one, dict(two, phrase="edited")]},
                        {"reviews": [one, {"id": 0}]}, {"reviews": [one, None]}):
            inputs.append(case([TERMS, DRAFTS, invalid]))
        for bad_id in (None, False, -1, 0.2, "0", 1, 2):
            inputs.append(case([TERMS, DRAFTS, {"reviews": [one, dict(two, id=bad_id)]}]))
        inputs.extend((case([TERMS, DRAFTS, REVIEWS, REVIEWS]), case([TERMS, {"names": []}, {"reviews": []}])))
        for index, outcome in enumerate(self.browser(inputs)):
            with self.subTest(index=index):
                self.assertIn("error", outcome)
                self.assertNotIn(PROJECT.description.strip(), outcome["error"])

    def test_check_size_before_first_charge_and_each_preview(self):
        # Hit the writing request's exact byte boundary before supplying any vocabulary.
        empty = {"terms": []}
        tiny = replace(PROJECT, description="x")
        body = hosted._stage_payload(MODELS[0], advance(tiny, STAGED, [empty]))
        extra = 32_000 - len(body.encode())
        exact = replace(PROJECT, description="x" + "天" * (extra // 3) + "x" * (extra % 3))
        oversized = replace(exact, description=exact.description + "x")
        large = {"names": ["Measuring Asteroid Periods " + str(i) + "天" * 220 for i in range(5)]}
        first, writer, early, terms, names = self.browser([
            case([], exact), case([empty], exact), case([], oversized),
            case([TERMS], exact), case([empty, large], exact),
        ])
        self.assertEqual(first["body"], hosted.preview_pipeline(exact, model=MODELS[0], variant=STAGED))
        self.assertEqual(len(writer["body"].encode()), 32_000)
        for item in (early, terms, names):
            self.assertIn("error", item)

    def test_submit_enforces_utf8_limit_unique_fields_and_suppresses_key_echoes(self):
        prefix, suffix = '{"terms":["', '"]}'
        room = 65_536 - len(prefix + suffix)
        exact = prefix + "星" * (room // 3) + "x" * (room % 3) + suffix
        sample = {"reviews": [{"id": 1, "reason": 'Quotes "id":1 and {"id":0}.'}, {"id": 0}]}
        content = [
            exact, "FENCED" + json.dumps(sample), exact[:-3] + "x" + suffix,
            '{"terms":["x"],"terms":[]}', r'{"terms":[],"ter\u006ds":[]}',
            r'{"reviews":[{"id":0,"\u0069d":1}]}', '[]', 'null', '{"bad":}',
            '{"terms":["@KEY@"]}', r'{"terms":["\u0073@REST@"]}',
        ]
        results = self.browser(content, SIGN_IN + """
(async()=>{
  let calls = 0;
  await signIn(()=>{
    const item = input[calls++].replace('@KEY@', credential).replace('@REST@', credential.slice(1));
    const fence = String.fromCharCode(96).repeat(3);
    return answer(item.startsWith('FENCED') ? fence+'json\\n'+item.slice(6)+'\\n'+fence : item,
      {prompt_tokens:-1, completion_tokens:1.5, cost:0.01});
  });
  const results = [];
  for (const _ of input) {
    const trace = {};
    try { results.push({reply:(await router.submit('approved', trace)).reply, trace}); }
    catch (error) { results.push({error:router.message(error), trace}); }
  }
  if (calls !== input.length) throw Error('Unexpected retry');
  output(results);
})();
""")
        self.assertEqual(results[0]["reply"], json.loads(exact))
        self.assertEqual(results[1]["reply"], sample)
        self.assertIn("64 KiB", results[2]["error"])
        for result in results[2:]:
            self.assertIn("error", result)
            self.assertNotIn("sk-or-", json.dumps(result))
            self.assertNotIn("prompt_tokens", result["trace"])
            self.assertNotIn("completion_tokens", result["trace"])
            self.assertEqual(result["trace"]["cost"], 0.01)

    def test_late_cancelled_request_cannot_clear_a_new_completion_or_disconnect(self):
        result = self.browser([], SIGN_IN + """
(async()=>{
  const calls = [];
  await signIn(({body, signal})=>new Promise(resolve=>{
    calls.push({body, signal, resolve});
    if (body === 'overlap') resolve(answer('{}'));
  }));
  const first = router.submit('first').catch(router.message);
  router.cancelRequest();
  const second = router.submit('second');
  calls[0].resolve({ok:false, status:401});
  const cancelled = await first;
  const overlap = await router.submit('overlap').catch(router.message);
  calls[1].resolve(answer('{"terms":[]}'));
  output({cancelled, overlap, fresh:await second, connected:router.connected(),
          calls:calls.map(({body, signal})=>[body, signal.aborted])});
})();
""")
        self.assertEqual(result["calls"], [["first", True], ["second", False]])
        self.assertTrue(result["connected"])
        self.assertIn("stopped", result["cancelled"])
        self.assertIn("already running", result["overlap"])
        self.assertEqual(result["fresh"]["reply"], {"terms": []})

    def test_assessment_requires_integer_id_tokens_but_accepts_integral_ratings(self):
        results = self.browser(["0", "-0", "0.0", "0e1", "false", '"0"'], SIGN_IN + """
(async()=>{
  let id;
  await signIn(()=>answer('{"reviews":[{"precision":4.0, "id": '+id+' }]}'));
  const results = [];
  for (id of input) {
    try { await router.submit('approved', {step:'evaluate'}); results.push(true); }
    catch { results.push(false); }
  }
  output(results);
})();
""")
        self.assertEqual(results, [True, True, False, False, False, False])
