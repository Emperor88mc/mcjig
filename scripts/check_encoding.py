#!/usr/bin/env python3
"""Fail if a tracked file contains UTF-8 that was decoded as a single-byte codepage.

Windows PowerShell 5.1's ``Get-Content | Set-Content -Encoding utf8`` round trip
reads UTF-8 bytes as cp1252, so one character outside ASCII is rewritten as two
to four characters. Git records the result as valid UTF-8, tests pass, lint
passes, and nothing looks wrong until a human reads the rendered page. It has
corrupted real files in this repository more than once.

Detection is by round trip rather than by a table of known bad sequences: a run
of characters that re-encodes to cp1252 bytes which then decode as *fewer*
UTF-8 characters is, by definition, text that was decoded with the wrong codec.
That also means this script contains no non-ASCII characters of its own, so it
can never report itself.

    python scripts/check_encoding.py
    python scripts/check_encoding.py --fix
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

# Binary formats are not text; a byte sequence in them means nothing.
SKIP_SUFFIXES = frozenset(
    {".jar", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".zip", ".whl", ".gz", ".class"}
)

# Mojibake always starts with a character in this range, because those are the
# high bytes of a multi-byte UTF-8 sequence standing alone.
LEAD_MIN = 0x80
LEAD_MAX = 0xFF

# The longest single UTF-8 character is 4 bytes, which becomes at most 4
# characters under cp1252. Look at most one longer to be safe.
MAX_SPAN = 5


def chars_to_bytes(chunk: str) -> bytes | None:
    """Map mis-decoded characters back to the bytes they came from.

    cp1252 is what the damage usually is, but five of its byte values (0x81,
    0x8D, 0x8F, 0x90, 0x9D) are undefined, and those are reachable: a UTF-8
    trailing byte of 0x9D decoded as cp1252 becomes U+009D, which cp1252 cannot
    re-encode. latin-1 covers the full 0x00-0xFF range, so it is the fallback
    that makes the round trip total.
    """
    out = bytearray()
    for char in chunk:
        for codec in ("cp1252", "latin-1"):
            try:
                out += char.encode(codec)
                break
            except UnicodeEncodeError:
                continue
        else:
            return None
    return bytes(out)


def mojibake_at(text: str, start: int) -> int:
    """Length of the mis-decoded run at ``start``, or 0 if it is genuine text.

    Returning a length means the caller can replace exactly that span, which is
    how ``--fix`` repairs without needing to know which character was intended.
    """
    if not (LEAD_MIN <= ord(text[start]) <= LEAD_MAX):
        return 0
    for width in range(2, MAX_SPAN + 1):
        raw = chars_to_bytes(text[start : start + width])
        if raw is None:
            break
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue  # not a valid UTF-8 sequence, so it is real text
        # Fewer characters out than in means bytes were collapsed: mis-decoded.
        if len(decoded) < width:
            return width
    return 0


def repair(text: str) -> tuple[str, int]:
    out: list[str] = []
    fixed = 0
    i = 0
    while i < len(text):
        width = mojibake_at(text, i)
        if width:
            raw = chars_to_bytes(text[i : i + width])
            out.append(raw.decode("utf-8") if raw else text[i])
            fixed += 1
            i += width
        else:
            out.append(text[i])
            i += 1
    return "".join(out), fixed


PROSE_SUFFIXES = frozenset({".md", ".rst", ".txt"})


def flattened_dashes(path: pathlib.Path, text: str) -> list[int]:
    """Line numbers where an em dash looks like it became " ? ".

    Encoding text as ASCII with replacement turns every non-ASCII character into
    a question mark, and a dash in the middle of a sentence is the usual victim:
    "already have ? a fork". That is not mis-decoded UTF-8, so the checks above
    cannot see it, and it reads as a typo rather than as corruption.

    Report-only on purpose. A " ? " in prose is not proof of anything, and a
    wrong automatic repair to an em dash would be a second silent edit.
    """
    if path.suffix.lower() not in PROSE_SUFFIXES:
        return []
    return [
        number
        for number, line in enumerate(text.splitlines(), 1)
        if " ? " in line or line.rstrip().endswith(" ?")
    ]


def tracked_files() -> list[pathlib.Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], capture_output=True, text=True, check=True
    ).stdout
    return [pathlib.Path(p) for p in out.split("\0") if p]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fix", action="store_true", help="repair the damage in place")
    args = parser.parse_args()

    files = tracked_files()
    damaged: list[tuple[pathlib.Path, int]] = []
    suspects: list[tuple[pathlib.Path, int]] = []
    repaired: list[tuple[pathlib.Path, int]] = []

    for path in files:
        if not path.exists() or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            damaged.append((path, -1))
            print(f"NOT UTF-8  {path}: {exc}", file=sys.stderr)
            continue

        if args.fix:
            new_text, count = repair(text)
            if count:
                # newline="" matters: the default translates \n to \r\n on
                # Windows, so a repair would quietly rewrite every line ending
                # in the file and bury the real change in the diff.
                with path.open("w", encoding="utf-8", newline="") as handle:
                    handle.write(new_text)
                repaired.append((path, count))
                text = new_text

        count = text.count("\ufffd")
        i = 0
        while i < len(text):
            width = mojibake_at(text, i)
            if width:
                count += 1
                i += width
            else:
                i += 1
        if count:
            damaged.append((path, count))

        for number in flattened_dashes(path, text):
            suspects.append((path, number))

    for path, count in repaired:
        print(f"repaired   {path}: {count} sequence(s)")

    remaining = [(p, c) for p, c in damaged if c != -1]
    if args.fix and remaining:
        print(
            f"\n{len(remaining)} file(s) still damaged after --fix. "
            "These may be genuinely non-ASCII text; read the diff before trusting it.",
            file=sys.stderr,
        )

    if damaged and not args.fix:
        for path, count in damaged:
            detail = "not valid UTF-8" if count == -1 else f"{count} mis-decoded sequence(s)"
            print(f"DAMAGED  {path}: {detail}", file=sys.stderr)
        print(
            f"\n{len(damaged)} of {len(files)} tracked file(s) contain text that was "
            "decoded with the wrong codec.\n"
            "Run `python scripts/check_encoding.py --fix`, then read the diff: the "
            "repair is only correct if the surrounding words still make sense.",
            file=sys.stderr,
        )
        return 1

    for path, number in suspects:
        print(
            f"SUSPECT  {path}:{number}: ' ? ' where an em dash probably was -- "
            "an ASCII encode turns '\u2014' into '?'",
            file=sys.stderr,
        )
    if suspects:
        print(
            f"\n{len(suspects)} line(s) may have had a dash flattened to '?'. "
            "Reported, not repaired: check each one.",
            file=sys.stderr,
        )

    if damaged:
        return 1 if remaining else 0

    print(f"ok: {len(files)} tracked file(s), encoding clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
