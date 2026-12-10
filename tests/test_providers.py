from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from mcjig import providers
from mcjig.errors import ChannelNotAllowed, ProviderError

PAPER_BASE = "https://fill.papermc.io/v3/projects/paper"
PAPER_BUILDS = PAPER_BASE + "/versions/{version}/builds"
VANILLA_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"

ALPHA_BUILD: dict[str, Any] = {
    "id": 58,
    "time": "2026-12-10T00:15:03Z",
    "channel": "ALPHA",
    "commits": [],
    "downloads": {
        "server:default": {
            "name": "paper-26.4-58.jar",
            "size": 55541254,
            "url": "https://fill-data.papermc.io/v1/objects/abc/paper-26.4-58.jar",
            "checksums": {"sha256": "a" * 64},
        }
    },
}


def load(fixtures_dir: Path, name: str) -> Any:
    return json.loads((fixtures_dir / name).read_text(encoding="utf-8"))


def install(monkeypatch: pytest.MonkeyPatch, routes: dict[str, Any]) -> None:
    def fake_get(url: str, **_kwargs: Any) -> Any:
        if url in routes:
            return routes[url]
        raise ProviderError(f"{url} -> 404")

    monkeypatch.setattr(providers, "get_json", fake_get)


@pytest.fixture
def paper_routes(fixtures_dir: Path) -> dict[str, Any]:
    return {
        PAPER_BASE: load(fixtures_dir, "paper_project.json"),
        PAPER_BUILDS.format(version="1.21.11"): load(fixtures_dir, "paper_builds.json"),
    }


def test_lists_versions_newest_first(
    monkeypatch: pytest.MonkeyPatch, paper_routes: dict[str, Any]
) -> None:
    install(monkeypatch, paper_routes)
    versions = providers.PaperProvider().list_versions()
    assert versions[0] == "26.4"
    assert "1.21.11" in versions
    assert versions.index("26.4") < versions.index("26.3") < versions.index("26.2")


def test_unparseable_versions_do_not_win(
    monkeypatch: pytest.MonkeyPatch, paper_routes: dict[str, Any]
) -> None:
    # A provider that adds one odd tag must not break "give me the newest".
    routes = dict(paper_routes)
    project = json.loads(json.dumps(routes[PAPER_BASE]))
    project["versions"]["26.4"].append("nightly-build")
    routes[PAPER_BASE] = project
    install(monkeypatch, routes)

    versions = providers.PaperProvider().list_versions()
    assert versions[0] == "26.4"
    assert versions[-1] == "nightly-build"


def test_resolves_a_pinned_version(
    monkeypatch: pytest.MonkeyPatch, paper_routes: dict[str, Any]
) -> None:
    install(monkeypatch, paper_routes)
    build = providers.PaperProvider().resolve("1.21.11")
    assert build.version == "1.21.11"
    assert build.build == "132"
    assert build.channel == "STABLE"
    assert build.artifact.name == "paper-1.21.11-132.jar"
    assert build.artifact.size == 54846016
    assert len(build.artifact.sha256 or "") == 64
    assert build.artifact.has_digest


def test_resolve_without_a_version_skips_versions_it_cannot_serve(
    monkeypatch: pytest.MonkeyPatch, paper_routes: dict[str, Any]
) -> None:
    install(monkeypatch, paper_routes)
    build = providers.PaperProvider().resolve()
    # 26.4 through 26.1 have no builds in this fixture; 1.21.11 is the newest
    # version that does, so the scan must walk down to it.
    assert build.version == "1.21.11"


def test_alpha_only_versions_need_an_explicit_opt_in(
    monkeypatch: pytest.MonkeyPatch, paper_routes: dict[str, Any]
) -> None:
    routes = dict(paper_routes)
    routes[PAPER_BUILDS.format(version="26.4")] = [ALPHA_BUILD]
    install(monkeypatch, routes)

    with pytest.raises(ChannelNotAllowed):
        providers.PaperProvider().resolve("26.4")

    build = providers.PaperProvider().resolve("26.4", allow_alpha=True)
    assert build.channel == "ALPHA"
    assert build.build == "58"


def test_newest_release_is_unaffected_by_an_alpha_only_version(
    monkeypatch: pytest.MonkeyPatch, paper_routes: dict[str, Any]
) -> None:
    routes = dict(paper_routes)
    routes[PAPER_BUILDS.format(version="26.4")] = [ALPHA_BUILD]
    install(monkeypatch, routes)
    # Default resolution must not silently hand a user an ALPHA build.
    assert providers.PaperProvider().resolve().channel == "STABLE"


@pytest.fixture
def vanilla_routes(fixtures_dir: Path) -> dict[str, Any]:
    manifest = load(fixtures_dir, "vanilla_manifest.json")
    routes: dict[str, Any] = {VANILLA_MANIFEST: manifest}
    for entry in manifest["versions"]:
        if entry["id"] == manifest["latest"]["release"]:
            routes[entry["url"]] = load(fixtures_dir, "vanilla_version_meta.json")
    return routes


def test_vanilla_resolves_the_latest_release(
    monkeypatch: pytest.MonkeyPatch, vanilla_routes: dict[str, Any]
) -> None:
    install(monkeypatch, vanilla_routes)
    build = providers.VanillaProvider().resolve()
    assert build.version == "26.4"
    assert build.artifact.url.endswith("server.jar")
    assert build.artifact.sha1


def test_vanilla_reports_the_required_java_version(
    monkeypatch: pytest.MonkeyPatch, vanilla_routes: dict[str, Any]
) -> None:
    install(monkeypatch, vanilla_routes)
    # 26.4 needs Java 25. This is the check that stops a confusing
    # UnsupportedClassVersionError twenty seconds into a boot.
    assert providers.VanillaProvider().required_java("26.4") == 25


def test_unknown_provider_names_the_known_ones() -> None:
    with pytest.raises(ProviderError, match="paper"):
        providers.get_provider("folia-but-not-really")
