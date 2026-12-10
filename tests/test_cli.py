from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from mcjig import cli
from mcjig.errors import McJigError


@pytest.mark.parametrize(("java_version", "exit_code"), [(17, 1), (21, 0)])
def test_doctor_reports_the_same_checks_in_text_and_json(
    java_version: int,
    exit_code: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class Paper:
        def list_versions(self):
            return ["1.21.11"]

        def resolve(self, version, *, allow_alpha):
            assert version == "1.21.11"
            assert allow_alpha
            return SimpleNamespace(provider="paper", version=version, build=132, channel="stable")

        def required_java(self, version):
            return 21

    class Offline:
        def list_versions(self):
            raise McJigError("offline provider")

    java = tmp_path / "java"
    cache = tmp_path / "cache"
    monkeypatch.setattr(cli, "find_java", lambda _: java)
    monkeypatch.setattr(cli, "java_major", lambda _: java_version)
    monkeypatch.setattr(cli, "default_cache_dir", lambda: cache)
    monkeypatch.setattr(cli.shutil, "disk_usage", lambda _: SimpleNamespace(free=3 * 1024**3))
    monkeypatch.setattr(cli, "PROVIDERS", {"paper": Paper, "offline": Offline})
    monkeypatch.setattr(cli, "get_provider", lambda _: Paper())

    command = ["doctor", "--version", "1.21.11"]
    assert cli.main([*command, "--json"]) == exit_code
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is (exit_code == 0)
    assert report["checks"][1] == {
        "name": "java",
        "status": "ok",
        "detail": str(java_version),
        "path": str(java),
    }
    assert report["checks"][-1] == {
        "name": "java for version",
        "status": "fail" if exit_code else "ok",
        "detail": f"1.21.11 needs Java 21+, you have {java_version}",
        "required": 21,
        "actual": java_version,
    }
    assert report["checks"][4]["status"] == "warn"

    assert cli.main(command) == exit_code
    python = f"{sys.version_info.major}.{sys.version_info.minor}"
    expected = [
        ("ok  ", "python", python),
        ("ok  ", "java", f"{java_version} ({java})"),
        ("ok  ", "cache", f"{cache} (3.0 GiB free)"),
        ("ok  ", "provider:paper", "1 versions reachable"),
        ("warn", "provider:offline", "offline provider"),
        ("ok  ", "resolve", "paper 1.21.11 build 132 (stable)"),
        (
            "FAIL" if exit_code else "ok  ",
            "java for version",
            f"1.21.11 needs Java 21+, you have {java_version}",
        ),
    ]
    footer = "1 problem(s) — fix the FAIL lines above" if exit_code else "ready"
    assert capsys.readouterr().out == (
        "\n".join(f"[{status}] {name:<22} {detail}" for status, name, detail in expected)
        + f"\n\n{footer}\n"
    )
