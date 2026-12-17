# Run the experimental model without an internet connection

The installed Python package can generate suggestions on a CPU with an
existing local GGUF. The model is a separate download. The [private astronomy adapter](V2-ADAPTER.md)
is separate from this application test. The command below uses the
package's experimental local generation path. The [V2 research recorder](V2.md#compare-first-attempts)
also handles revisions and scientific assessments. It runs from the
checkout and uses the installed package.

These instructions cover **CPython 3.12 on x86-64 Linux** with compatible
manylinux wheels. Use matching systems for both steps. Start with
the `v2` checkout. Keep the installation files and model private.
The [portable app](../README.md) alone does not contain the inference
runtime.

## Prepare on a connected machine

Use a build environment with pip, wheel and setuptools 77.0.3 or newer.
The tested checkout was `95c8f86`. The dependency file below was added
after that revision. Build the local package from the current trusted
checkout and stage the six tested runtime dependencies. Use a new
directory. Every third-party package is pinned by version and SHA-256.
The extra index supplies the prebuilt CPU runtime.

```sh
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
printf 'backronym[local]==%s --hash=sha256:%s\n' "${version%%-*}" "${hash%% *}" >> "$kit/install.txt"
sha256sum "$kit/install.txt"
printf 'Prepared in %s\n' "$kit"
```

Record the last checksum independently. The locally built wheel's hash
can differ across builds. Transfer the kit to the offline machine through
a trusted channel. The seven wheels totaled about 49 MB in this test.
The [baseline GGUF](TRIALS.md#conditions-and-limits) takes another
1.11 GB. If using that exact checkpoint, verify its SHA-256 against the
linked record before opening it. Check the source, terms and digest
independently for a different file.

## Install and run offline

From the directory containing `install.txt`, compare its hash with the
one recorded during preparation. Use a fresh virtual environment. The
installation below searches only the transferred wheels. Run it from a
private copy of the kit, keeping the original available for future checks.

```sh
sha256sum install.txt
umask 077
python -m venv .venv
.venv/bin/python -m pip install --no-index --find-links=. --require-hashes -r install.txt
.venv/bin/python -m pip check
.venv/bin/backronym --help
```

Supply the path to the verified model. A successful command may still
return an empty list when a draft fails the spelling or phrase checks.

```sh
.venv/bin/backronym SPIN \
  'Our survey searches for pulsars in nearby nebulae. We do not estimate rotation rates.' \
  --model /path/to/trusted.gguf --lock Pulsars --max-internal 1 --limit 1 --json
```

For a different platform, prepare compatible binaries and verify their
hashes separately. These pins describe one tested environment. A missing
wheel or a checksum mismatch should stop installation. Check the Python
version, CPU architecture and transferred files before trying again.

## Verification on 13 December 2026

We created a clean environment outside the package source directory with
a fresh home directory, no API key and no package cache. During installation
and inference we used Linux `strace -f` to make `socket` and `connect`
return `ENETDOWN` for the test and its subprocesses. A separate socket
probe confirmed the restriction. We checked imports came from the new
environment and ran `pip check`. The original package install used
`--no-index` with local wheels. We repeated the install using the hashed
requirements above in a second fresh environment.

The SPIN command loaded the unchanged Qwen3 1.7B Q4_K_M file through
llama-cpp-python 0.3.38 and returned valid JSON with **zero eligible
names**. This generation command uses a different prompt from the
[initials experiment](V2-BASELINE.md#can-the-model-write-a-usable-title-if-we-enforce-the-initials).

We also used the installed package to evaluate the public DUST revision
in a new process through the checkout's V2 recorder. It returned five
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
