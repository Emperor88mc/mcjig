"""Content-addressed artifact cache.

A server jar is 50-60 MB and CI runs it dozens of times a day. Downloading it
once per job is wasteful; downloading it once per *machine* is free. Objects
are stored under their own digest, so a corrupted or swapped jar can never be
mistaken for the real one.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import urllib.request
from pathlib import Path

from .errors import DownloadError, IntegrityError

CHUNK = 1 << 20
USER_AGENT = "mcjig/0.1 (+https://github.com/emperor88mc/mcjig)"


def default_cache_dir() -> Path:
    override = os.environ.get("MCJIG_CACHE")
    if override:
        return Path(override)
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "mcjig"


def _digest_file(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


class Cache:
    """On-disk store for server jars, keyed by digest."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root is not None else default_cache_dir()
        self.objects = self.root / "objects"

    def path_for(self, name: str, digest: str) -> Path:
        return self.objects / digest[:2] / digest / name

    def fetch(
        self, url: str, name: str, *, sha256: str | None = None, sha1: str | None = None
    ) -> Path:
        """Return a verified local copy of ``url``, downloading at most once."""
        algo, expected = ("sha256", sha256) if sha256 else ("sha1", sha1)
        if not expected:
            raise ValueError("refusing to cache an unverified artifact: no digest given")

        dest = self.path_for(name, expected)
        if dest.exists():
            if _digest_file(dest, algo) == expected:
                return dest
            dest.unlink()  # corrupt: evict and re-fetch

        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=dest.parent, suffix=".part")
        tmp = Path(tmp_name)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with os.fdopen(fd, "wb") as out, urllib.request.urlopen(req, timeout=60) as resp:
                shutil.copyfileobj(resp, out, CHUNK)
            actual = _digest_file(tmp, algo)
            if actual != expected:
                raise IntegrityError(f"{name}: expected {algo} {expected}, got {actual}")
            os.replace(tmp, dest)
        except IntegrityError:
            tmp.unlink(missing_ok=True)
            raise
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            raise DownloadError(f"could not download {url}: {exc}") from exc
        return dest

    def add_local(self, path: Path) -> tuple[Path, str]:
        """Import a jar from disk, returning its cached path and sha256."""
        src = Path(path)
        if not src.is_file():
            raise DownloadError(f"no such file: {src}")
        digest = _digest_file(src, "sha256")
        dest = self.path_for(src.name, digest)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        return dest, digest
