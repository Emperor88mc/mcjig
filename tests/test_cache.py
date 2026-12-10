from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from mcjig.cache import Cache
from mcjig.errors import IntegrityError


@pytest.fixture
def jar(tmp_path: Path) -> Path:
    path = tmp_path / "paper-1.21.11-132.jar"
    path.write_bytes(b"PK\x03\x04" + b"not really a jar" * 500)
    return path


def test_add_local_computes_a_digest(tmp_path: Path, jar: Path) -> None:
    cache = Cache(tmp_path / "cache")
    cached, digest = cache.add_local(jar)
    assert digest == hashlib.sha256(jar.read_bytes()).hexdigest()
    assert cached.exists()
    assert cached.read_bytes() == jar.read_bytes()


def test_add_local_is_idempotent(tmp_path: Path, jar: Path) -> None:
    cache = Cache(tmp_path / "cache")
    first, d1 = cache.add_local(jar)
    second, d2 = cache.add_local(jar)
    assert d1 == d2
    assert first == second


def test_fetch_verifies_and_caches(tmp_path: Path, jar: Path) -> None:
    digest = hashlib.sha256(jar.read_bytes()).hexdigest()
    cache = Cache(tmp_path / "cache")
    got = cache.fetch(jar.as_uri(), jar.name, sha256=digest)
    assert got.read_bytes() == jar.read_bytes()
    # Second call is served from disk, not the network.
    assert cache.fetch(jar.as_uri(), jar.name, sha256=digest) == got


def test_fetch_rejects_a_tampered_cache_entry(tmp_path: Path, jar: Path) -> None:
    digest = hashlib.sha256(jar.read_bytes()).hexdigest()
    cache = Cache(tmp_path / "cache")
    got = cache.fetch(jar.as_uri(), jar.name, sha256=digest)
    got.write_bytes(b"swapped by something else")
    again = cache.fetch(jar.as_uri(), jar.name, sha256=digest)
    assert again.read_bytes() == jar.read_bytes()


def test_fetch_refuses_a_digest_mismatch(tmp_path: Path, jar: Path) -> None:
    cache = Cache(tmp_path / "cache")
    wrong = "0" * 64
    with pytest.raises(IntegrityError):
        cache.fetch(jar.as_uri(), jar.name, sha256=wrong)


def test_fetch_refuses_unverified_artifacts(tmp_path: Path, jar: Path) -> None:
    cache = Cache(tmp_path / "cache")
    with pytest.raises(ValueError):
        cache.fetch(jar.as_uri(), jar.name)
