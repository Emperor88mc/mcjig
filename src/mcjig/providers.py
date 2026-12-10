"""Providers: where a server jar comes from.

A provider answers three questions — which versions exist, which build to use,
and where the bytes are. Everything else in mcjig is provider-agnostic, which
is the point: adding a new server flavour is a self-contained adapter, not a
change to the harness.

Adding one is the intended first contribution. See docs/adapter-authoring.md.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from .errors import ChannelNotAllowed, NetworkError, ProviderError
from .versions import Version

USER_AGENT = "mcjig/0.1 (+https://github.com/emperor88mc/mcjig)"
_TIMEOUT = 30

# Preferred first. ALPHA is gated: it is usually the *only* build available
# for a brand-new Minecraft version, so refusing it outright would make the
# tool useless on release day.
CHANNEL_RANK = {"STABLE": 0, "BETA": 1, "ALPHA": 2}


def get_json(url: str, *, timeout: int = _TIMEOUT, retries: int = 3) -> dict | list:
    """GET a JSON document, retrying transient failures.

    Providers rate-limit and CDNs blip; a CI tool that fails on the first
    socket hiccup is a CI tool people disable.
    """
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise ProviderError(f"{url} -> 404") from exc
            last = exc
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            last = exc
        if attempt < retries - 1:
            time.sleep(0.5 * 2**attempt)
    raise NetworkError(f"could not reach {url}: {last}") from last


@dataclass(frozen=True)
class Artifact:
    name: str
    url: str
    size: int | None
    sha256: str | None = None
    sha1: str | None = None
    #: Set when the artifact is already on disk and needs no download.
    #: Providers that wrap a local file use this instead of a ``file:`` URL,
    #: which is not portable across platforms.
    local_path: Path | None = None

    @property
    def has_digest(self) -> bool:
        return bool(self.sha256 or self.sha1)


@dataclass(frozen=True)
class Build:
    provider: str
    version: str
    build: str
    channel: str
    artifact: Artifact
    released: str | None = None


class Provider(ABC):
    """A source of Minecraft server jars."""

    id: str = ""
    label: str = ""
    #: True if the provider is implemented but not yet exercised end to end.
    experimental: bool = False

    @abstractmethod
    def list_versions(self) -> list[str]:
        """Version strings, newest first."""

    @abstractmethod
    def resolve(self, version: str | None = None, *, allow_alpha: bool = False) -> Build:
        """Pick a concrete build. ``None`` means "the newest sensible one"."""

    def required_java(self, version: str) -> int | None:
        """Minimum JVM major version, if the provider knows it."""
        return None

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.id!r}>"


class PaperProvider(Provider):
    """PaperMC, via the fill v3 API.

    Paper retired ``api.papermc.io/v2`` — it now answers 410 Gone — in favour
    of ``fill.papermc.io/v3``. Every tool that hard-coded v2 broke at once.
    """

    id = "paper"
    label = "Paper"
    BASE = "https://fill.papermc.io/v3/projects/paper"

    def __init__(self) -> None:
        self._versions: list[str] | None = None

    def list_versions(self) -> list[str]:
        if self._versions is None:
            data = get_json(self.BASE)
            groups = data.get("versions", {}) if isinstance(data, dict) else {}
            flat: list[str] = []
            for group in groups.values():
                flat.extend(group)
            # API groups by major line and orders newest-first internally;
            # re-sort so callers get one consistent ordering.
            self._versions = _newest_first(flat)
        return list(self._versions)

    def _builds(self, version: str) -> list[dict]:
        data = get_json(f"{self.BASE}/versions/{version}/builds")
        if not isinstance(data, list):
            raise ProviderError(f"unexpected builds payload for paper {version}")
        return data

    def resolve(self, version: str | None = None, *, allow_alpha: bool = False) -> Build:
        candidates = [version] if version else self.list_versions()
        if not candidates:
            raise ProviderError("paper reports no versions")

        for candidate in candidates:
            try:
                builds = self._builds(candidate)
            except ProviderError:
                continue
            if not builds:
                continue
            best = min(builds, key=lambda b: CHANNEL_RANK.get(b.get("channel", "ALPHA"), 9))
            channel = best.get("channel", "ALPHA")
            if channel == "ALPHA" and not allow_alpha:
                if version:
                    raise ChannelNotAllowed(
                        f"paper {candidate} has only ALPHA builds. "
                        "Pass --allow-alpha to use one; it is a development build."
                    )
                continue
            dl = (best.get("downloads") or {}).get("server:default")
            if not dl:
                raise ProviderError(
                    f"paper {candidate} build {best.get('id')} has no server download"
                )
            return Build(
                provider=self.id,
                version=candidate,
                build=str(best.get("id")),
                channel=channel,
                released=best.get("time"),
                artifact=Artifact(
                    name=dl["name"],
                    url=dl["url"],
                    size=dl.get("size"),
                    sha256=(dl.get("checksums") or {}).get("sha256"),
                ),
            )
        raise ProviderError("no usable paper build found")


class VanillaProvider(Provider):
    """Mojang's own server, via the piston-meta version manifest."""

    id = "vanilla"
    label = "Vanilla"
    MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"

    def __init__(self) -> None:
        self._manifest: dict | None = None

    def _meta(self) -> dict:
        if self._manifest is None:
            data = get_json(self.MANIFEST)
            if not isinstance(data, dict):
                raise ProviderError("unexpected version manifest payload")
            self._manifest = data
        return self._manifest

    def list_versions(self) -> list[str]:
        return [v["id"] for v in self._meta().get("versions", []) if v.get("type") == "release"]

    def resolve(self, version: str | None = None, *, allow_alpha: bool = False) -> Build:
        manifest = self._meta()
        if version is None:
            version = manifest.get("latest", {}).get("release")
            if not version:
                raise ProviderError("manifest has no latest release")
        entry = next((v for v in manifest.get("versions", []) if v["id"] == version), None)
        if entry is None:
            raise ProviderError(f"vanilla has no version {version!r}")
        meta = get_json(entry["url"])
        server = (meta.get("downloads") or {}).get("server")
        if not server:
            raise ProviderError(f"vanilla {version} publishes no server download")
        return Build(
            provider=self.id,
            version=version,
            build=version,
            channel=entry.get("type", "release"),
            released=entry.get("releaseTime"),
            artifact=Artifact(
                name=f"minecraft-server-{version}.jar",
                url=server["url"],
                size=server.get("size"),
                sha1=server.get("sha1"),
            ),
        )

    def required_java(self, version: str) -> int | None:
        entry = next((v for v in self._meta().get("versions", []) if v["id"] == version), None)
        if entry is None:
            return None
        try:
            meta = get_json(entry["url"])
        except (NetworkError, ProviderError):
            return None
        return (meta.get("javaVersion") or {}).get("majorVersion")


class LocalProvider(Provider):
    """A jar you already have — a fork, a patched build, a snapshot from CI.

    Server flavours are numerous and long-tailed. A universal escape hatch is
    worth more than a fifth adapter.
    """

    id = "local"
    label = "Local jar"

    def __init__(self, path: Path | str, version: str = "custom") -> None:
        self.path = Path(path)
        self.version = version

    def list_versions(self) -> list[str]:
        return [self.version]

    def resolve(self, version: str | None = None, *, allow_alpha: bool = False) -> Build:
        from .cache import Cache  # local import: avoids a cycle at module load

        cached, digest = Cache().add_local(self.path)
        return Build(
            provider=self.id,
            version=version or self.version,
            build=digest[:12],
            channel="LOCAL",
            artifact=Artifact(
                name=self.path.name,
                url=self.path.resolve().as_uri(),
                size=self.path.stat().st_size,
                sha256=digest,
                local_path=cached,
            ),
        )


PROVIDERS: dict[str, type[Provider]] = {
    PaperProvider.id: PaperProvider,
    VanillaProvider.id: VanillaProvider,
}


def get_provider(name: str) -> Provider:
    try:
        return PROVIDERS[name]()
    except KeyError:
        known = ", ".join(sorted(PROVIDERS))
        raise ProviderError(f"unknown provider {name!r}; known: {known}") from None


def _newest_first(raws: list[str]) -> list[str]:
    """Newest first, with anything unparseable pushed to the back.

    Sorting then reversing would put the unparseable ones on top, which is
    how a provider that adds one odd version tag breaks "newest" resolution
    for everyone.
    """
    valid: list[tuple[Version, str]] = []
    invalid: list[str] = []
    for raw in raws:
        try:
            valid.append((Version.parse(raw), raw))
        except ValueError:
            invalid.append(raw)
    valid.sort(key=lambda pair: pair[0]._key(), reverse=True)
    return [raw for _, raw in valid] + sorted(invalid)
