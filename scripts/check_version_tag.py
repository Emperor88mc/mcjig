#!/usr/bin/env python3
"""Verify that a release tag matches the version in pyproject.toml.

A tag and a packaged version that disagree produce a release whose artifacts do
not match its name, which is unfixable after the fact: PyPI does not allow
re-uploading a version, and deleting a tag does not delete a release. Checking
before the build is cheap.

    python scripts/check_version_tag.py v0.1.2

Reads from pyproject.toml rather than importing the package, so it cannot be
fooled by a stale ``__version__`` that was not bumped alongside the metadata.
"""

from __future__ import annotations

import pathlib
import sys

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11 has no tomllib
    try:
        import tomli as tomllib  # type: ignore[no-redef]
    except ModuleNotFoundError:
        raise SystemExit(
            "need Python 3.11+ (tomllib) or `pip install tomli` to read pyproject.toml"
        ) from None

ROOT = pathlib.Path(__file__).resolve().parents[1]


def packaged_version(pyproject: pathlib.Path = ROOT / "pyproject.toml") -> str:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return data["project"]["version"]


def module_version(package: pathlib.Path = ROOT / "src" / "mcjig" / "__init__.py") -> str | None:
    """The version string declared in the package, if it declares one."""
    for line in package.read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            return line.split("=", 1)[1].strip().strip("\"'")
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(f"usage: {argv[0]} <tag>", file=sys.stderr)
        return 2

    tag = argv[1].strip()
    version = packaged_version()
    declared = module_version()

    problems = []
    if tag.lstrip("v") != version:
        problems.append(f"tag {tag!r} does not match pyproject version {version!r}")
    if declared is not None and declared != version:
        problems.append(f"src/mcjig/__init__.py says {declared!r}, pyproject says {version!r}")

    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)

    if problems:
        return 1

    print(f"tag and version agree: {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
