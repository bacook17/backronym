"""Stage the pinned Qwen3 base and six Linux CPU wheels. Offline unless explicitly requested."""

import argparse
from contextlib import closing
from hashlib import sha256
from http.client import HTTPException, HTTPSConnection
import os
from pathlib import Path
from shutil import disk_usage
from tempfile import TemporaryDirectory
from typing import NamedTuple
from urllib.parse import urljoin, urlsplit


class _File(NamedTuple):
    url: str
    size: int
    sha256: str

    @property
    def path(self) -> Path:
        if self.url.endswith(".gguf"):
            return Path("bundle/base.gguf")
        return Path("wheels") / self.url.rsplit("/", 1)[1]


_PYPI = "https://files.pythonhosted.org/packages/"
# Use exact files, including the CPU build. No resolver, tokens or private index settings.
_FILES = (
    _File(
        "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/d7f544eead698dbd1f15126ef60b45a1e1933222/"
        "Qwen3-1.7B-Q4_K_M.gguf",
        1_107_409_472, "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897",
    ),
    _File(
        _PYPI + "3f/27/4570e78fc0bf5ea0ca45eb1de3818a23787af9b390c0b0a0033a1b8236f9/"
        "diskcache-5.6.3-py3-none-any.whl",
        45_550, "5e31b2d5fbad117cc363ebaf6b689474db18a1f6438bc82358b024abd4c2ca19",
    ),
    _File(
        _PYPI + "62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/"
        "jinja2-3.1.6-py3-none-any.whl",
        134_899, "85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67",
    ),
    _File(
        "https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.38/"
        "llama_cpp_python-0.3.38-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
        33_067_224, "9a27213ff2b65614f3a25d87cf1721829588ed475650e84ded16a8dedb033426",
    ),
    _File(
        _PYPI + "4f/a7/aeedb5140afa41fc74c225e9184ab96723a6e873b6ee1c9fede7283456d8/"
        "markupsafe-3.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
        22_985, "8e124f974786f831d6043728e38296969d3579db8896fe004682f5758e613581",
    ),
    _File(
        _PYPI + "99/61/522b973ba38987b22a4a71beaed2ea6ac9fd4f687baaa2bc9a45100625e0/"
        "numpy-2.5.5-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
        15_720_599, "704d819265e5d1064d932968e9ee85fff2103ccc78c05b878c06943ba27b8507",
    ),
    _File(
        _PYPI + "49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/"
        "typing_extensions-4.16.0-py3-none-any.whl",
        45_571, "481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8",
    ),
)


class _FileError(ValueError):
    """A failure message safe to show without revealing a temporary download URL."""


def _copy(source, item: _File, destination=None):
    digest = sha256()
    remaining = item.size
    while block := source.read(min(remaining + 1, 1024 * 1024)):
        remaining -= len(block)
        if remaining < 0:
            raise _FileError(f"Too much data for {item.path}.")
        digest.update(block)
        if destination is not None:
            destination.write(block)
    if remaining or digest.hexdigest() != item.sha256:
        raise _FileError(f"Size or SHA-256 mismatch for {item.path}.")


def _fetch(item: _File, destination):
    url = item.url
    # Ignore proxy and account settings. Follow only HTTPS redirects to the file hosts.
    for _ in range(5):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in {
            "files.pythonhosted.org", "github.com", "release-assets.githubusercontent.com",
            "huggingface.co", "us.aws.cdn.hf.co", "cas-bridge.xethub.hf.co",
        }:
            raise _FileError(f"Unexpected download host for {item.path}.")
        target = parts.path + ("?" + parts.query if parts.query else "")
        with closing(HTTPSConnection(parts.netloc, timeout=60)) as connection:
            connection.request("GET", target, headers={"User-Agent": "BACKRONYM-setup"})
            with connection.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308) and response.getheader("Location"):
                    url = urljoin(url, response.getheader("Location"))
                    continue
                if response.status != 200:
                    raise _FileError(f"HTTP {response.status} for {item.path}.")
                if response.getheader("Content-Length") not in (None, str(item.size)):
                    raise _FileError(f"Wrong download size for {item.path}.")
                _copy(response, item, destination)
                return
    raise _FileError(f"Too many redirects for {item.path}.")


def _download(root: Path, item: _File):
    path = root / item.path
    path.parent.mkdir(mode=0o700, exist_ok=True)
    if disk_usage(path.parent).free < item.size:
        raise ValueError(f"Not enough disk space for {item.path}.")
    with TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / "partial"
        with staged.open("xb") as stream:
            try:
                _fetch(item, stream)
            except _FileError:
                raise
            except (OSError, HTTPException, ValueError):
                raise ValueError(f"Could not download {item.path}. Check connection and disk space.") from None
        # Publish only a complete file and never replace another copy, even in a race.
        os.link(staged, path)


def prepare(root: Path, *, download: bool = False) -> None:
    """Verify all existing files before making any requested downloads."""
    if type(download) is not bool:
        raise ValueError("Choose True or False for download.")
    for folder in (root, root / "wheels", root / "bundle"):
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            raise ValueError("Use a trusted directory without links for the kit, wheels and bundle.")
    missing = []
    for item in _FILES:
        path = root / item.path
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Expected a regular file for {item.path}.")
        if path.is_file():
            with path.open("rb") as stream:
                _copy(stream, item)
        else:
            missing.append(item)
    if missing and not download:
        raise ValueError(f"Missing {missing[0].path}. Supply the files locally or opt in with --download.")
    if missing:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    for item in missing:
        print(f"Downloading {item.path} ({item.size:,} bytes)", flush=True)
        _download(root, item)
    print("Verified the Qwen3 base and six Linux CPU wheels.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folder", type=Path, help="Directory containing bundle/ and wheels/")
    parser.add_argument("--download", action="store_true",
                        help="Fetch missing public files from Hugging Face, GitHub and PyPI (up to 1.16 GB)")
    args = parser.parse_args(argv)
    try:
        prepare(args.folder, download=args.download)
    except (ValueError, OSError) as error:
        parser.exit(2, f"Setup stopped. {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
