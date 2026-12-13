# Astronomy naming baseline

These five fictional project briefs exercise locked phrases, banned terms, and different spelling limits. Use the same briefs and prompt to compare a frontier model with a local GGUF before and after training or quantization.

## Export prompts

```python
from pathlib import Path

from backronym import Request
from backronym.models import build_prompt

briefs = [
    Request(
        target="FRIDAY",
        description=(
            "A Python package fits parametric models to radio interferometric "
            "visibilities using automatic differentiation."
        ),
        locks=("Radio Interferometric Data",),
        banned=("Fast",),
        max_internal=1,
    ),
    Request(
        target="LENS",
        description=(
            "Train a model on simulated images of galaxies to estimate "
            "ellipticities for weak lensing in the presence of image noise."
        ),
        locks=("Noisy Shapes",),
        banned=("Neural",),
        max_internal=0,
    ),
    Request(
        target="DUST",
        description=(
            "Deblend far-infrared emission from overlapping dust sources by "
            "fitting spectral templates to multiband images."
        ),
        locks=("Spectral Templates",),
        max_internal=0,
    ),
    Request(
        target="ORBIT",
        description=(
            "Fit optical light curves of eclipsing binaries to estimate orbital "
            "inclination and propagate photometric uncertainties."
        ),
        locks=("Binary Inclinations",),
        banned=("Optimal",),
        max_internal=2,
    ),
    Request(
        target="PULSE",
        description=(
            "Bring together observations of millisecond pulsars from several "
            "radio observatories to estimate pulse arrival times and display "
            "timing residuals."
        ),
        locks=("Timing Residuals",),
        banned=("Precision",),
        max_internal=None,
    ),
]

for request in briefs:
    Path(f"{request.target}.prompt.txt").write_text(build_prompt(request), encoding="utf-8")
```

Paste each prompt into a fresh conversation with your chosen model. Save the response for each target as `<TARGET>.answers.json`. The requested format is a JSON object with a `candidates` array of name strings. The parser also accepts a standalone JSON array or a fenced JSON block.

## Validate answers

With `briefs` defined as above, run the imported responses through the naming engine.

```python
from backronym import generate
from backronym.models import parse_candidates

for request in briefs:
    response = Path(f"{request.target}.answers.json").read_text(encoding="utf-8")
    try:
        drafts = parse_candidates(response)
    except ValueError as error:
        print(request.target, error)
        continue
    result = generate(request, answers=response)
    print(request.target, f"{len(drafts)} drafts, {len(result.candidates)} shown")
    for candidate in result.candidates:
        print(candidate.phrase, f"({candidate.internal} internal letters)")
```

Record the model and version, run date, generation settings when available, raw response, and validated names. The engine applies the same spelling and phrase checks it uses for local suggestions and shows up to five names for these briefs. Compare parse success, the number of distinct names shown, and how well those names describe the methods and science. Record any inaccurate terminology or unsupported claims alongside the names.

## Run the same briefs offline

Install the optional runtime with `python -m pip install '.[local]'`. Supply the full path to a chat-compatible GGUF file already on your machine.

```python
for request in briefs:
    result = generate(request, model_path="/path/to/model.gguf")
    print(request.target, [candidate.phrase for candidate in result.candidates])
```

The runtime reuses the most recently loaded file within the process and runs on CPU. The chat context is 4,096 tokens, including instructions, the project description, and generated text. If a request exceeds the context, shorten it to the project's purpose and methods. For timing comparisons, record hardware, first-run load time, and generation time with the model already loaded.
