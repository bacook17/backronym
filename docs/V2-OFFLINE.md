# Run the experimental model without an internet connection

Prepare the Python software on a connected computer and move it to a
computer that can stay offline. You can check the installation before
adding any model files. The current [V2 demo](V2-DEMO.md) uses
`python -IB -m backronym.astronomy`. Its usual writing step needs a
connected assistant. Use `--offline` for the experimental local writer.

- **Six-stage local experiment** · Supply the current private astronomy
  adapter, focused writer, tokenizer and exact base. See the
  [file list and input format](V2-DEMO.md#fully-offline-experiment).

- **Earlier trained writer and astronomy reviewer** · Use `python -m backronym.creator`
  with a trusted [four-file bundle](V2-CREATION.md#run-entirely-offline).
  The trained adapters are still private.
- **Plain model** · Use `backronym` with one local GGUF. This is the
  earlier baseline. A base model alone cannot run the trained writer.

Use **CPython 3.12 on x86-64 Linux** on both machines, with venv and pip
available. The pinned NumPy wheel requires glibc 2.27 or newer. Check with
`getconf GNU_LIBC_VERSION`. Other platforms need their own verified wheels.
Keep the kit and model files private. The [portable app](../README.md)
alone does not include the inference runtime.

## Download the public files once

If you already have the trained adapters and tokenizer, the optional
[setup tool](../tools/v2_download.py) can fetch the matching
[Qwen3 base](TRIALS.md#conditions-and-limits) and six Linux wheels.
From a trusted checkout, choose a private folder outside the repository.
The download can take up to **1.16 GB**. The second command checks the
same files with no network access.

```sh
python -ISB tools/v2_download.py ~/backronym-kit --download
python -ISB tools/v2_download.py ~/backronym-kit
```

This prepares `bundle/base.gguf` and `wheels/`. No installation, model
run or private adapter download takes place. Only `--download` allows
connections to Hugging Face, GitHub and PyPI file hosts. The tool makes
direct HTTPS requests without an account, proxy or project description.
It checks sizes and SHA-256 hashes, reuses matching files and never
replaces an existing file. Use a filesystem supporting hard links.
After an interruption, repeat the command to fetch missing files.
On a mismatch, check the source or start in a fresh folder.
If a region uses an unrecognized download host, the tool stops. You can
place the matching files in the same paths manually and run the offline
check before installation.

For the trained kit, follow its installation instructions after staging.
For a source build below, you can replace the entire `pip download`
command with `cp ~/backronym-kit/wheels/*.whl "$kit/"` if the staging
folder contains only the six matching dependencies. Transfer the base
file separately with the adapters and tokenizer.

## Prepare on a connected machine

Run these commands from a clean, trusted `v2` checkout with pip, wheel
and setuptools 77.0.3 or newer. They build BACKRONYM and stage six
dependencies, each pinned by version and SHA-256. The extra index supplies
the prebuilt CPU runtime. The `local-v2` extra in BACKRONYM 0.1.0.dev3
also supports the plain model.

```sh
(
  set -eu
  umask 077
  kit=$(mktemp -d)
  python -m pip wheel --no-index --no-build-isolation --no-deps -w "$kit" .
  python -m pip download --only-binary=:all: --require-hashes \
    --index-url https://pypi.org/simple \
    --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu \
    -r tools/v2-cpu-linux-py312.txt -d "$kit"
  cp tools/v2-cpu-linux-py312.txt "$kit/install.txt"
  set -- "$kit"/backronym-*.whl
  test "$#" -eq 1 && test -f "$1" || exit 1
  wheel=${1##*/}
  version=${wheel#backronym-}
  hash=$(sha256sum "$1")
  printf 'backronym[local-v2]==%s --hash=sha256:%s\n' "${version%%-*}" "${hash%% *}" >> "$kit/install.txt"
  sha256sum "$kit/install.txt"
  printf 'Prepared in %s\n' "$kit"
)
```

Record the printed SHA-256 of `install.txt` separately. Each build can
have a different hash. Transfer the directory through a trusted channel.
The seven wheels take about 49 MB. Transfer model files separately and
verify their sources, terms and hashes before use. The [baseline
GGUF](TRIALS.md#conditions-and-limits) alone takes another 1.11 GB.

## Install and run offline

Start in a fresh copy of the directory containing `install.txt`. Replace
`PASTE_HASH_HERE` with the 64 characters you recorded on the build machine.
Installation stops if the list has changed. Pip checks each wheel against
that list and uses only the local files.

```sh
(
  set -eu
  umask 077
  printf '%s  install.txt\n' 'PASTE_HASH_HERE' | sha256sum --check --strict -
  if test -e .venv || test -L .venv; then
    echo 'Use a fresh directory without a .venv folder.' >&2
    exit 1
  fi
  python -I -m venv .venv
  .venv/bin/python -I -m pip --isolated install --no-index --find-links=. \
    --only-binary=:all: --require-hashes -r install.txt
  .venv/bin/python -I -m pip --isolated check
  .venv/bin/python -IB -c 'import backronym.astronomy, llama_cpp, numpy'
  .venv/bin/python -IB -m backronym.astronomy --help
)
```

The help text should list `--bundle` and `--offline`. The import check loads the CPU
runtime without reading any weights. If a check fails, stop and verify the
transfer, Python version and platform. Use a fresh directory for each try.

### Use the six-stage workflow

Verify the two local astronomy files before asking your assistant to
write names. Add `--offline` to the check if you also have the current
writer and tokenizer. Either check runs without a connection.

```sh
.venv/bin/python -IB -m backronym.astronomy --bundle /path/to/bundle --check
```

Use the [Skill](SKILL.md#optional-local-astronomy) with an approved brief
for the connected version. For an entirely offline attempt with all four
files, try this from the installation directory.

```sh
.venv/bin/python -IB -m backronym.astronomy --bundle /path/to/bundle --offline <<'JSON'
{"target":"TIDES","description":"We track infrared emission from dust in nearby supernovae.","max_internal":0}
JSON
```

The writer may take several minutes or produce an empty shortlist. It
never switches to an external model. Avoid sensitive text in shell history.

### Use the earlier trained writer

Supply the directory containing the verified base model, both adapters
and one vocabulary. A request can finish with no qualifying names. Missing
files give a local error and never cause a hosted request.

```sh
.venv/bin/python -I -m backronym.creator MAP 'We measure asteroid rotation periods.' \
  --local /path/to/bundle --max-internal 0
```

### Use one plain GGUF

Supply the path to the verified model. A successful command may still
return an empty list when a draft fails the spelling or phrase checks.

```sh
.venv/bin/backronym SPIN \
  'Our survey searches for pulsars in nearby nebulae. We do not estimate rotation rates.' \
  --model /path/to/trusted.gguf --lock Pulsars --max-internal 1 --limit 1 --json
```

## Installation check on 20 December 2026

From [the private software revision](https://github.com/bacook17/backronym/commit/514a798c7e4c9e0b87fb7c56279f19e4695c8c11)
we built the `0.1.0.dev3` wheel twice with the same bytes. On x86-64
Linux with CPython 3.12 we installed it in a fresh environment from
local files, with socket creation and connections denied. Two IPv6
socket probes during installation were blocked. Dependency, import and
model checks passed. Neither local inference path attempted a socket.

- **Offline.** Using the TIDES request above, the trained writer returned
  three distinct names that passed spelling. The local review kept two.
  The first used the standard spelling of “supernovae”. The second
  split it into two words, a mistake the reviewer noticed but still
  let through. The run took
  about 105 seconds on this CPU.
- **Connected writer.** For a six-letter test, we passed the actual local
  vocabulary and brief to a fresh Codex session. Both drafts passed
  spelling and local assessment. The two local steps took about 40 and
  42 seconds. The writer needed a connection. The local commands ran
  with network access denied.
- **Replay.** The installed Python callback and assistant helper each
  reproduced 1,000 saved connected cases, including 50 failed attempts,
  and all eight demo cases. Each showed 1,137 names across 869 of the
  1,000 projects, and 12 across the eight. Replay used stored model replies.

These are installation checks. The TIDES example is familiar. The
[matched comparison](V2-STAGES.md) measures how often both AI readers
liked a displayed result on varied projects. Local inference time and
exact outputs can vary with hardware.

## Installation check on 18 December 2026

We built 0.1.0.dev2 on Linux x86-64 with CPython 3.12 and staged the
six previously downloaded wheels with networking disabled. In a fresh
environment with pip 25.0.1 the dependency check, native imports and
creator help passed. The installer stopped on a changed requirements file,
a damaged wheel or a missing wheel. We tested installation using local
files. We did not contact the package indexes or run inference. The
[earlier model checks](V2-WRITER.md#reproducibility) used the private
research bundles.

## Verification on 13 December 2026

We tested the earlier plain model at `95c8f86` in a clean environment
outside the package source directory with a fresh home directory, no API
key and no package cache. During installation and inference we used Linux
`strace -f` to make `socket` and `connect` return `ENETDOWN` for the test
and its subprocesses. A separate socket probe confirmed the restriction.
We checked imports came from the new environment and ran `pip check`.
The original package install used `--no-index` with local wheels.
We repeated the install in a second fresh environment with the same six
pinned dependencies and the earlier `local` extra, checking hashes on all
seven wheels.

The SPIN command loaded the unchanged Qwen3 1.7B Q4_K_M file through
llama-cpp-python 0.3.38 and returned valid JSON with **zero eligible
names**. This generation command uses a different prompt from the
[initials experiment](V2-BASELINE.md#can-the-model-write-a-usable-title-if-we-enforce-the-initials).

We also used the installed package to evaluate the public DUST revision
in a new process through the checkout's
[V2 recorder](V2.md#compare-first-attempts). It returned five
drafts, all with the wrong first letter and missing a required phrase.
It accepted the erroneous original. That outcome matched the earlier
six-project plain run, but the replies differed. Only two of five titles
matched at the same positions. The standalone response used 382 tokens
versus 373 in the earlier sequence. Both used 690 prompt tokens and the
same model digest, runtime version and recorded settings, including seed
42. We ran DUST alone again using the second installation with the
same socket restrictions. Both standalone recordings were identical
except for elapsed time. Project order and process state differed from
the original six-project run. A [follow-up](#why-project-order-mattered)
reproduced both responses by changing how the model reused context.

To run this installation check from the repository root, set `KIT` to
the directory with the installed environment and `MODEL` to the trusted
baseline file. The code prints counts only. It uses one public project
for diagnosis and does not replace a complete first-attempt evaluation.

```sh
PYTHONPATH=tools "$KIT/.venv/bin/python" - "$MODEL" <<'PY'
from pathlib import Path
import sys
from backronym.models import _load_model
from v2 import PROJECTS, evaluate, evaluation_projects
from v2_local import record
from v2_loss import check_model

path = Path(sys.argv[1]).resolve()
expected = "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"
check_model(path, expected)
projects = [p for p in evaluation_projects(PROJECTS) if p["target"] == "DUST"]
run = record(_load_model(str(path)), projects, "base", expected)
print(evaluate(projects, run)["totals"])
PY
```

These checks establish that the existing third-party model can run
offline on this setup. Repeat the installation and quality checks with
any future adapted export before describing it as ready to use.

## Why project order mattered

We tested whether the runtime's reuse of a shared prompt prefix could
explain the DUST difference. On the unchanged GGUF with llama-cpp-python
0.3.38 and seed 42 we isolated the two conditions below. We used separate
processes, the same settings and recorder revision `85e7ab2`. We included
no worked examples or answer keys.

1. Capture the runtime's input IDs for the plain VEIL and DUST projects
   by intercepting `create_completion` before generation. In both processes,
   load the model, call `reset()` and evaluate the 685 VEIL input IDs with
   `eval()`, without generating a VEIL reply.
2. In one process leave that context available. In the other call
   `reset()` again. Call `v2_local.record` on just the DUST project.
3. Record `model.n_tokens` and the input length at the first `eval()`
   during DUST. Compare the parsed JSON reply to the private
   standalone and original six-project recordings.

| Context before DUST | Tokens reused | Newly evaluated | Reply tokens | Exact parsed JSON match |
| --- | ---: | ---: | ---: | --- |
| VEIL context available | 159 | 531 | 373 | Earlier full run |
| Context reset | 0 | 690 | 382 | Both standalone runs |

Both conditions used the same plain DUST prompt of 690 tokens. Reuse
of a shared prefix can change the answer on this setup. The test does
not establish the numerical cause or a change in quality.

The research recorder now resets context before each project, including
after resumption. The loaded weights remain in memory. We repeated the
VEIL prefill with this change and left the context available to the
recorder. It evaluated all 690 tokens and returned the same parsed reply
as both standalone runs. Preserve the original results and report any
restarts.
