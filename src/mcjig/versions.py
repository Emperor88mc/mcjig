"""Minecraft version strings, across both numbering schemes.

Minecraft renamed its versions. Through 1.21.x the scheme was
``1.<minor>.<patch>``. From late 2026 it is date-shaped: ``26.1``, ``26.2``,
``26.4``. Both appear in the wild, both appear in the same manifests, and a
tool that sorts them as strings puts ``26.4`` before ``1.21.11``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import total_ordering

_RE = re.compile(
    r"^(?P<nums>\d+(?:\.\d+)*)"  # 1.21.11 or 26.4
    r"(?:-(?P<pre>[0-9A-Za-z.\-]+))?$"  # -rc-2, -pre3, -snapshot-N
)

_PRERELEASE_MARKERS = ("rc", "pre", "snapshot", "alpha", "beta")


@total_ordering
@dataclass(frozen=True)
class Version:
    """A parsed Minecraft version.

    Ordering is numeric across schemes, so ``1.21.11 < 26.4``. A prerelease
    sorts before the release it precedes: ``26.4-rc-2 < 26.4``.
    """

    raw: str
    parts: tuple[int, ...]
    prerelease: str | None = None

    @classmethod
    def parse(cls, raw: str) -> Version:
        text = raw.strip()
        m = _RE.match(text)
        if not m:
            raise ValueError(f"not a Minecraft version: {raw!r}")
        parts = tuple(int(p) for p in m.group("nums").split("."))
        return cls(raw=text, parts=parts, prerelease=m.group("pre"))

    @property
    def is_prerelease(self) -> bool:
        return self.prerelease is not None

    def _key(self) -> tuple:
        # Release > prerelease at the same numeric version.
        return (self.parts, 0 if self.is_prerelease else 1)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self._key() < other._key()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    def __str__(self) -> str:
        return self.raw


def sort_versions(raws: list[str]) -> list[str]:
    """Sort version strings oldest to newest; unparseable ones go last."""
    parsed: list[tuple[Version | None, str]] = []
    for raw in raws:
        try:
            parsed.append((Version.parse(raw), raw))
        except ValueError:
            parsed.append((None, raw))
    parsed.sort(key=lambda pair: (pair[0] is None, pair[0] or Version("0", (0,)), pair[1]))
    return [raw for _, raw in parsed]


def newest(raws: list[str], *, include_prerelease: bool = False) -> str | None:
    """Newest version in a list, optionally excluding prereleases."""
    candidates = []
    for raw in raws:
        try:
            v = Version.parse(raw)
        except ValueError:
            continue
        if v.is_prerelease and not include_prerelease:
            continue
        candidates.append(v)
    return max(candidates, key=lambda v: v._key()).raw if candidates else None
