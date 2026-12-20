"""Download only pinned model inputs or verify a local cache. Uses the standard library."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import Request, urlopen

LOCK = Path(__file__).with_name("sources.lock.json")


def verified(data, item):
    return len(data) == item["size"] and hashlib.sha256(data).hexdigest() == item["sha256"]


def get_file(base, package, key, check, gh):
    item = package["files"][key]
    path = PurePosixPath(package["folder"], key)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Invalid asset path {path}")
    dest = base / path
    if not dest.resolve().is_relative_to(base):
        raise ValueError(f"Outside download directory: {path}")
    if dest.exists():
        if dest.is_file() and verified(dest.read_bytes(), item):
            return 0
        raise ValueError(f"Different local file at {path}. Use an empty directory to re-fetch.")
    if check:
        raise FileNotFoundError(path)
    repo = package["repository"]
    revision = package["revision"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("Expected a GitHub repository pinned to a commit")
    url = f"https://raw.githubusercontent.com/{repo}/{revision}/{quote(key)}"
    for attempt in range(4):
        try:
            if gh:
                data = subprocess.check_output(
                    [
                        "gh",
                        "api",
                        "--hostname",
                        "github.com",
                        "-H",
                        "Accept: application/vnd.github.raw+json",
                        f"repos/{repo}/git/blobs/{item['blob']}",
                    ],
                    timeout=90,
                )
            else:
                request = Request(url, headers={"User-Agent": "Auromix-PICO-Robot-import/0.2"})
                with urlopen(request, timeout=45) as response:
                    data = response.read(item["size"] + 1)
            if not verified(data, item):
                raise ValueError(f"Invalid SHA-256 or size for {path}")
            break
        except (OSError, subprocess.SubprocessError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        f.write(data)
    temporary = Path(f.name)
    try:
        # Atomic creation without overwriting an unrelated local file.
        dest.hardlink_to(temporary)
    finally:
        temporary.unlink(missing_ok=True)
    return len(data)


def main():
    packages = json.loads(LOCK.read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--robot", choices=packages)
    parser.add_argument(
        "--check", action="store_true", help="Verify local files without network I/O"
    )
    parser.add_argument("--gh", action="store_true", help="Use the GitHub CLI as a transport")
    args = parser.parse_args()
    base = args.directory.resolve()
    with ThreadPoolExecutor(max_workers=4) as workers:
        for name in [args.robot] if args.robot else packages:
            package = packages[name]
            futures = [
                workers.submit(get_file, base, package, key, args.check, args.gh)
                for key in package["files"]
            ]
            count = sum(f.result() for f in futures)
            print(f"{name}: {len(futures)} files verified, {count} bytes downloaded")


if __name__ == "__main__":
    main()
