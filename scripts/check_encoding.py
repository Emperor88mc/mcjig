#!/usr/bin/env python3
"""Fail if a tracked file contains mis-decoded UTF-8.

Windows PowerShell 5.1's `Get-Content | Set-Content -Encoding utf8` round trip
reads UTF-8 bytes as a single-byte codepage, so a character like "—" (UTF-8
`E2 80 94`) is rewritten as the three characters `â€”`. Git records it as valid
UTF-8, tests still pass, and the damage only shows up when someone reads the
rendered file.

This has caught real corruption three times in this repository, always authored
on Windows and always invisible to every other check. A cheap guard is what
stops it being a recurring embarrassment.

    python scripts/check_encoding.py [--fix]

`--fix` repairs the sequences that have an unambiguous single character.
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

# Each signature is a leading fragment of UTF-8 bytes decoded as cp1252.
# U+00C3 (Ã), U+00C2 (Â) and U+00E2+U+20AC (â€) do not occur in English prose
# except as this exact mistake.
SIGNATURES = {
    "\u00c3": "UTF-8 decoded as Latin-1 ('Ã…' sequences)",
    "\u00c2": "UTF-8 decoded as Latin-1 ('Â…' sequences)",
    "\u00e2\u20ac": "UTF-8 decoded as cp1252 ('â€¦' sequences)",
    "\u00e2\u0080": "UTF-8 decoded as Latin-1 ('â€¦' sequences)",
    "\ufffd": "irreversible replacement character",
}

# Only sequences with exactly one correct interpretation are auto-fixed.
REPAIRS = {
    "\u00e2\u20ac\u201d": "\u2014",  # em dash
    "\u00e2\u20ac\u201c": "\u2013",  # en dash
    "\u00e2\u20ac\u009c": "\u201c",  # left double quote
    "\u00e2\u20ac\u009d": "\u201d",  # right double quote
    "\u00e2\u20ac\u2122": "\u2019",  # right single quote
    "\u00e2\u20ac\u00a6": "\u2026",  # ellipsis
    "\u00c2\u00a0": "\u00a0",        # non-breaking space
}

SKIP_SUFFIXES = {".jar", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".zip", ".whl"}


def tracked_files() -> list[pathlib.Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], capture_output=True, text=True, check=True
    ).stdout
    return [pathlib.Path(p) for p in out.split("\0") if p]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fix", action="store_true", help="repair unambiguous sequences")
    args = parser.parse_args()

    damaged: list[tuple[pathlib.Path, str]] = []
    fixed = 0

    for path in tracked_files():
        if not path.exists() or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            damaged.append((path, f"not valid UTF-8: {exc}"))
            continue

        if args.fix:
            original = text
            for bad, good in REPAIRS.items():
                text = text.replace(bad, good)
            if text != original:
                path.write_text(text, encoding="utf-8")
                fixed += 1

        for signature, why in SIGNATURES.items():
            if signature in text:
                damaged.append((path, why))
                break

    for path, why in damaged:
        print(f"DAMAGED  {path}: {why}", file=sys.stderr)

    if fixed:
        print(f"repaired {fixed} file(s)")
        return 0

    if damaged:
        print(
            f"\n{len(damaged)} file(s) contain mis-decoded UTF-8.\n"
            "Run `python scripts/check_encoding.py --fix`, then review the diff:\n"
            "a repair is only correct if the surrounding text still reads properly.",
            file=sys.stderr,
        )
        return 1

    print(f"ok: {len(tracked_files())} tracked file(s), encoding clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
