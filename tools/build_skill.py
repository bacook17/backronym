"""Build a local Codex and Claude Code marketplace with an offline checker."""

import argparse
import json
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parents[1]
NAME = "backronym"
MARKET = "backronym-local"
DESCRIPTION = "Suggest astronomy project names that spell a chosen word and fit the science."


def write_manifest(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build(destination: Path) -> None:
    """Write a new local marketplace. Only explicitly listed files can enter it."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Choose a new output directory. Already present: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        root = Path(tmp) / "marketplace"
        plugin = root / "plugins" / NAME
        common = {"name": NAME, "version": "0.1.0-dev.2", "description": DESCRIPTION, "license": "MIT"}
        write_manifest(plugin / ".claude-plugin/plugin.json", {**common, "author": {"name": "Ben Cook"}})
        write_manifest(plugin / ".codex-plugin/plugin.json", {**common, "skills": "./skills/"})

        source = f"./plugins/{NAME}"
        write_manifest(root / ".claude-plugin/marketplace.json", {
            "name": MARKET, "owner": {"name": "Ben Cook"}, "description": DESCRIPTION,
            "plugins": [{"name": NAME, "source": source, "description": DESCRIPTION}],
        })
        write_manifest(root / ".agents/plugins/marketplace.json", {
            "name": MARKET,
            "plugins": [{"name": NAME, "source": {"source": "local", "path": source}}],
        })

        skill = plugin / "skills" / NAME
        checker = skill / "scripts" / "check"
        package = checker / "backronym"
        package.mkdir(parents=True)
        (plugin / ".claude-plugin/icon.png").write_bytes((ROOT / "skills/backronym.png").read_bytes())
        (plugin / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())
        (plugin / "README.md").write_bytes((ROOT / "skills/README.md").read_bytes())
        (skill / "SKILL.md").write_bytes((ROOT / "skills" / NAME / "SKILL.md").read_bytes())
        (checker / "__main__.py").write_bytes((ROOT / "tools/skill_checker.py").read_bytes())
        (package / "__init__.py").touch()
        for filename in (
            "_payload.py", "_replay.py", "align.py", "pipeline.py", "review.py",
            "shortlist.py", "types.py", "verification.py",
        ):
            (package / filename).write_bytes((ROOT / "src/backronym" / filename).read_bytes())
        root.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory outside the source files")
    args = parser.parse_args()
    try:
        build(args.destination)
    except OSError as exc:
        parser.exit(1, f"Could not build the Skill. {exc}\n")
    print(args.destination.resolve())
