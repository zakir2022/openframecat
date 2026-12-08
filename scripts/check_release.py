"""Check that a release tag, the package version, CITATION.cff and CHANGELOG.md agree.

Usage: python scripts/check_release.py v0.1.0
Run by the release workflow before anything is uploaded.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(tag: str) -> int:
    init = (ROOT / "src/openframecat/__init__.py").read_text()
    version = re.search(r'__version__ = "([^"]+)"', init).group(1)
    cff = (ROOT / "CITATION.cff").read_text()
    cff_version = re.search(r"^version:\s*(\S+)", cff, flags=re.M).group(1).strip("\"'")
    changelog = (ROOT / "CHANGELOG.md").read_text()
    problems = []
    if tag.lstrip("v") != version:
        problems.append(f"tag {tag} != __version__ {version}")
    if cff_version != version:
        problems.append(f"CITATION.cff version {cff_version} != __version__ {version}")
    if re.search(r"(dev|a|b|rc)\d*$", version):
        problems.append(f"{version} is a pre-release version")
    if f"## [{version}]" not in changelog:
        problems.append(f"CHANGELOG.md has no section for [{version}]")
    for p in problems:
        print("ERROR:", p)
    if not problems:
        print(f"OK: release {version}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
