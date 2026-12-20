"""Verify installed Skills with scripted replies on Linux. See docs/SKILL.md.

Run inside a loopback-only network namespace. Each CLI uses a fresh temporary
profile. No account, external service or model is needed.
"""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_stream(self, events):
        buf = "".join(events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(buf)))
        self.end_headers()
        self.wfile.write(buf)

    def do_POST(self):
        if self.path.split("?")[0] == "/v1/messages":
            self.claude()
        else:
            self.codex()

    def claude(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = json.dumps(body["messages"], ensure_ascii=False)
        loaded = json.dumps(self.server.instructions, ensure_ascii=False)[1:-1] in messages
        self.server.turn.append(("backronym:backronym" in json.dumps(body), loaded, "MARS" in messages))
        usage = dict(input_tokens=1, output_tokens=2)
        message = dict(id="msg_test", type="message", role="assistant", content=[], model=body["model"],
                       stop_reason=None, stop_sequence=None, usage=usage)

        def event(kind, **data):
            return f"event: {kind}\ndata: {json.dumps(dict(type=kind, **data))}\n\n"

        self.send_stream([
            event("message_start", message=message),
            event("content_block_start", index=0, content_block=dict(type="text", text="")),
            event("content_block_delta", index=0, delta=dict(type="text_delta", text="done")),
            event("content_block_stop", index=0),
            event("message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=usage),
            event("message_stop"),
        ])

    def codex(self):
        if self.path != "/v1/responses" or "Authorization" in self.headers:
            self.send_error(403)
            return
        items = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
        server = self.server
        step = len(server.turn)
        texts = [c["text"] for m in items if m.get("type") == "message"
                 for c in m["content"] if "text" in c]
        loaded = any(server.instructions in text for text in texts)
        advertised = any(server.description in text for text in texts)
        results = {m["call_id"]: m["output"] for m in items if m.get("type") == "function_call_output"}
        server.turn.append((advertised, loaded, results))

        if loaded and step < len(server.commands):
            command = server.commands[step]
            item = dict(id=f"fc_{step}", type="function_call", call_id=f"call_{step}",
                        name="exec_command", arguments=json.dumps(dict(cmd=command, login=False)),
                        status="completed")
        else:
            item = dict(id="msg_ack", type="message", status="completed", role="assistant",
                        content=[dict(type="output_text", text="done", annotations=[])])
        response = dict(id=f"resp_{step}", object="response", status="in_progress", output=[],
                        model="fixture-response")
        events = []

        def emit(kind, **fields):
            event = json.dumps(dict(type=kind, sequence_number=len(events), **fields))
            events.append(f"event: {kind}\ndata: {event}\n\n")

        emit("response.created", response=response)
        emit("response.output_item.added", output_index=0, item=dict(item, status="in_progress"))
        emit("response.output_item.done", output_index=0, item=item)
        emit("response.completed", response=dict(response, output=[item], status="completed"))
        self.send_stream(events)


def check_staged(checker, *, cwd, env=None):
    """Replay all three assistant tasks directly against a packaged checker."""
    record = dict(target="TIDES", max_internal=0, replies=[])

    def step(stage):
        run = subprocess.run(
            [sys.executable, "-ISB", checker], cwd=cwd, env=env, check=True,
            input=json.dumps(record).encode(), capture_output=True, timeout=20,
        )
        task = json.loads(run.stdout)
        assert task["stage"] == stage
        return task

    assert step("expand")["fields"] == {}
    terms = ["infrared emission", "dust", "supernovae", "dust"]
    record["replies"].append(dict(terms=terms))
    assert step("generate")["fields"] == dict(
        target="TIDES", max_internal=0, locks=[], banned=[], optional_vocabulary=terms,
    )
    title = "Tracking Infrared Dust Emission from Supernovae"
    record["replies"].append(dict(names=["Wrong start", title, title.lower()]))
    assert step("evaluate")["fields"] == dict(names=[dict(id=0, phrase=title)])
    record["replies"].append(dict(reviews=[
        dict(id=0, faithful=True, precision=4, clarity=4, flair=1, reason="Clear."),
    ]))
    assert step("done") == dict(
        stage="done", counts=dict(returned=3, passed=2, distinct=1, ranked=1, shown=1),
        suggestions=[dict(phrase=title, marked="[T]racking [I]nfrared [D]ust [E]mission from [S]upernovae",
                          score=94, reason="Clear.")],
    )


def check(root, server, host):
    binary = shutil.which(host)
    if not binary:
        raise SystemExit(f"Install {host} on PATH first.")
    binary = os.path.abspath(binary)
    # CLI wrappers may need a user-installed Node. Keep executable lookup
    # independent of our change into the temporary working directory.
    path = os.pathsep.join(os.path.abspath(p) for p in os.get_exec_path() if p)
    for name in ("home", "codex-home", "run", "tmp"):
        (root / name).mkdir()
    env = dict(HOME=str(root / "home"), CODEX_HOME=str(root / "codex-home"),
               PATH=path, TMPDIR=str(root / "tmp"), LC_ALL="C.UTF-8",
               NO_PROXY="127.0.0.1,localhost", HTTP_PROXY="http://127.0.0.1:9",
               HTTPS_PROXY="http://127.0.0.1:9", ALL_PROXY="http://127.0.0.1:9")

    def run(args):
        return subprocess.run(args, cwd=root / "run", env=env, check=True, stdout=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, text=True, timeout=45).stdout

    def plugin(*args):
        return run([*flags, "plugin", *args])

    _, header, body = Path("skills/backronym/SKILL.md").read_text(encoding="utf-8").split("---", 2)
    server.description = next(line.removeprefix("description: ") for line in header.splitlines()
                              if line.startswith("description: "))
    assert server.description
    server.instructions = body.strip()
    market = root / "market"
    run([sys.executable, "-ISB", Path("tools/build_skill.py").resolve(), market])
    if host == "claude":
        flags = [binary]
        env.update(CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1",
                   ANTHROPIC_BASE_URL=f"http://127.0.0.1:{server.server_port}",
                   ANTHROPIC_API_KEY="fixture-only", API_TIMEOUT_MS="10000")
    else:
        flags = codex_flags(binary, server.server_port)
    print(run([binary, "--version"]).strip())
    name = "backronym@backronym-local"
    plugin("marketplace", "add", market)
    plugin("install" if host == "claude" else "add", name)
    profile = root / ("home/.claude" if host == "claude" else "codex-home")
    skill, = profile.glob("plugins/cache/backronym-local/backronym/*/skills/backronym/SKILL.md")
    assert skill.read_bytes() == Path("skills/backronym/SKILL.md").read_bytes()
    check_staged(skill.parent / "scripts/check", cwd=root / "run", env=env)
    print("Installed checker replayed staged TIDES creation and scored the one distinct valid name 94.")
    if host == "claude":
        assert name in plugin("list")
        for prefix in ("", "/backronym:backronym "):
            server.turn = []
            run([binary, "-p", prefix + "MARS demo", "--no-session-persistence", "--strict-mcp-config",
                 "--tools", "Skill", "--output-format", "text"])
            (advertised, loaded, argument), = server.turn
            print(f"{prefix.strip() or 'plain'} advertised={advertised} loaded={loaded}")
            assert advertised and argument and loaded == bool(prefix)
    else:
        check_codex(root, server, flags, run, skill)
    plugin("uninstall" if host == "claude" else "remove", name)
    plugin("marketplace", "remove", "backronym-local")
    assert name not in plugin("list")
    print("Install, activation and removal passed.")


def codex_flags(binary, port):
    provider = ('model_providers.fixture={name="Fixture",'
                f'base_url="http://127.0.0.1:{port}/v1",'
                'wire_api="responses",requires_openai_auth=false,request_max_retries=0,stream_max_retries=0}')
    return [binary, "--disable", "remote_plugin", "--disable", "apps", "--disable", "daemon_auto_start",
            "-c", "analytics.enabled=false", "-c", "check_for_update_on_startup=false",
            "-c", 'model_provider="fixture"', "-c", provider]


def check_codex(root, server, flags, run, skill):
    review = json.loads(Path("examples/review.json").read_text())
    creation = dict(target="MAP", max_internal=0, proposals=[
        dict(phrase="Measuring Small Asteroid Periods", precision=4, clarity=4, flair=1),
        dict(phrase="Measuring Asteroid Periods", precision=4, clarity=4, flair=1),
    ])
    checker = shlex.quote(str(skill.parent / "scripts/check"))
    server.commands = []
    for file, data in [("review.json", review), ("locked.json", dict(review, locks=["Noisy Shapes"])),
                       ("creation.json", creation)]:
        (root / "run" / file).write_text(json.dumps(data))
        server.commands.append(f"{shlex.quote(sys.executable)} -ISB {checker} < {file}")

    prompt = ("Check LENS proposed names in review.json with the BACKRONYM checker. "
              "Check them again with the phrase Noisy Shapes required, using locked.json. "
              "Separately rank the MAP proposals in creation.json.")
    for prefix in ("", "$backronym ", "$backronym:backronym "):
        server.turn = []
        events = run([*flags, "exec", "-m", "fixture-response", "--ephemeral", "--json",
                      "--skip-git-repo-check", "--sandbox", "read-only", prefix + prompt])
        assert json.loads(events.splitlines()[-1])["type"] == "turn.completed"
        advertised, loaded, _ = server.turn[0]
        print(f"{prefix.strip() or 'plain'}: advertised={advertised} loaded={loaded}")
        assert advertised
        if prefix != "$backronym:backronym ":
            assert not loaded
            continue
        assert loaded and len(server.turn) == 4
        for i, expected in enumerate(([None, 94, 76], [None, 94, None])):
            output = server.turn[i + 1][2][f"call_{i}"]
            assert "Process exited with code 0" in output
            rows = json.loads(output.split("Output:\n", 1)[1])["reviews"]
            assert [row["overall"] for row in rows] == expected
            assert rows[1]["marked"] == "[L]earning [E]llipticities from [N]oisy [S]hapes"
            if i:
                assert "Missing required phrase: Noisy Shapes" in rows[2]["issues"]
            print(f"checker {i + 1}: {expected}")
        output = server.turn[3][2]["call_2"]
        assert "Process exited with code 0" in output
        result = json.loads(output.split("Output:\n", 1)[1])
        assert result["counts"]["shown"] == 2
        first, second = result["suggestions"]
        assert first["marked"] == "[M]easuring [A]steroid [P]eriods"
        assert first["score"] == 94 and second["score"] < first["score"]
        print("MAP ranked both names, rewarding the more direct spelling.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions to run this check.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=["codex", "claude"])
    args = parser.parse_args()
    try:
        interfaces = [name for _, name in socket.if_nameindex()]
    except OSError as error:
        raise SystemExit(f"Cannot verify network isolation. {error}") from None
    if interfaces != ["lo"]:
        raise SystemExit("A loopback-only network namespace is required. See docs/SKILL.md.")
    with tempfile.TemporaryDirectory() as tmp, HTTPServer(("127.0.0.1", 0), Fixture) as fixture:
        threading.Thread(target=fixture.serve_forever, daemon=True).start()
        try:
            check(Path(tmp), fixture, args.host)
        finally:
            fixture.shutdown()
