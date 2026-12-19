"""Build the offline CLI and local web app as a Python archive."""

import argparse
from contextlib import suppress
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


SOURCE = Path(__file__).resolve().parents[1] / "src" / "backronym"
FILES = (
    "__init__.py",
    "__main__.py",
    "_payload.py",
    "_replay.py",
    "_transport.py",
    "hosted.py",
    "pipeline.py",
    "review.py",
    "align.py",
    "cli.py",
    "compose.py",
    "engine.py",
    "models.py",
    "server.py",
    "suggest.py",
    "terms.py",
    "types.py",
    "verification.py",
    "static/app.js",
    "static/index.html",
    "static/orbit.svg",
    "static/style.css",
)
ENTRY_POINT = b"from backronym.cli import main\n\nraise SystemExit(main())\n"


def build(destination: Path) -> None:
    """Write a new zipapp from an explicit list of regular source files."""
    if any(path.is_symlink() for path in (SOURCE.parent, SOURCE, SOURCE / "static")):
        raise ValueError("Archive source directories must not be symbolic links.")

    contents = BytesIO()
    with ZipFile(contents, "w") as archive:
        license_file = SOURCE.parents[1] / "LICENSE"
        if license_file.is_symlink() or not license_file.is_file():
            raise ValueError("Expected a regular LICENSE file.")
        members = {"__main__.py": ENTRY_POINT, "LICENSE": license_file.read_bytes()}
        for name in FILES:
            path = SOURCE / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Expected a regular source file at {path}.")
            members[f"backronym/{name}"] = path.read_bytes()
        for name, data in members.items():
            entry = ZipInfo(name)
            entry.create_system = 3
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)

    destination.parent.mkdir(parents=True, exist_ok=True)
    output = destination.open("xb")
    try:
        with output:
            output.write(contents.getbuffer())
    except (OSError, KeyboardInterrupt):
        with suppress(OSError):
            destination.unlink()
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new path for the .pyz archive")
    args = parser.parse_args()
    try:
        build(args.destination)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not build the app. {exc}\n")
    print(args.destination.resolve())


if __name__ == "__main__":
    main()
