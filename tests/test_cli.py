"""CLI tests.

The CLI is the primary interface, so it gets tested through `main(argv)` rather
than by poking at functions — that way the argparse wiring is covered too.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

import mcjig
from mcjig import cli, providers
from mcjig.errors import McJigError
from mcjig.providers import LocalProvider

PAPER_BASE = "https://fill.papermc.io/v3/projects/paper"
PAPER_BUILDS = PAPER_BASE + "/versions/{version}/builds"


def load(fixtures_dir: Path, name: str) -> Any:
    return json.loads((fixtures_dir / name).read_text(encoding="utf-8"))


@pytest.fixture
def paper_online(monkeypatch: pytest.MonkeyPatch, fixtures_dir: Path) -> None:
    routes = {
        PAPER_BASE: load(fixtures_dir, "paper_project.json"),
        PAPER_BUILDS.format(version="1.21.11"): load(fixtures_dir, "paper_builds.json"),
    }

    def fake_get(url: str, **_kwargs: Any) -> Any:
        if url in routes:
            return routes[url]
        raise providers.ProviderError(f"{url} -> 404")

    monkeypatch.setattr(providers, "get_json", fake_get)


@pytest.fixture
def local_provider(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the CLI at a local jar so nothing is downloaded."""
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    jar = tmp_path / "local-server.jar"
    jar.write_bytes(b"PK\x03\x04 stand-in")
    monkeypatch.setattr(cli, "get_provider", lambda _name: LocalProvider(jar))
    return jar


def run_cli(argv: list[str]) -> int:
    return cli.main(argv)


def test_version_flag_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        run_cli(["--version"])
    assert excinfo.value.code == 0
    assert "mcjig" in capsys.readouterr().out


def test_no_subcommand_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as excinfo:
        run_cli([])
    assert excinfo.value.code == 2


def test_unknown_provider_is_rejected_by_argparse() -> None:
    with pytest.raises(SystemExit) as excinfo:
        run_cli(["versions", "--provider", "nope"])
    assert excinfo.value.code == 2


# -- versions --------------------------------------------------------------


def test_versions_prints_newest_first(
    paper_online: None, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(["versions", "--provider", "paper", "--limit", "3"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == "26.4"
    assert len(lines) == 3


def test_versions_without_limit_prints_everything(
    paper_online: None, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(["versions"]) == 0
    assert "1.21.11" in capsys.readouterr().out


# -- resolve ---------------------------------------------------------------


def test_resolve_prints_the_build_it_would_use(
    paper_online: None, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(["resolve", "--version", "1.21.11"]) == 0
    out = capsys.readouterr().out
    assert "build    : 132 (STABLE)" in out
    assert "paper-1.21.11-132.jar" in out
    assert "5ffef465" in out


def test_resolve_reports_a_missing_version(
    paper_online: None, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(["resolve", "--version", "1.0.0"]) == 1
    assert "mcjig:" in capsys.readouterr().err


# -- doctor ----------------------------------------------------------------


def test_doctor_reports_ok_on_a_healthy_machine(
    monkeypatch: pytest.MonkeyPatch,
    paper_online: None,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(cli, "find_java", lambda _explicit=None: "java")
    monkeypatch.setattr(cli, "java_major", lambda _java: 21)

    assert run_cli(["doctor", "--version", "1.21.11"]) == 0
    out = capsys.readouterr().out
    assert "[ok  ] java" in out
    assert "ready" in out


def test_doctor_fails_when_java_is_too_old(
    monkeypatch: pytest.MonkeyPatch,
    paper_online: None,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(cli, "find_java", lambda _explicit=None: "java")
    monkeypatch.setattr(cli, "java_major", lambda _java: 17)

    # Vanilla 26.4 needs Java 25; Paper 1.21.11 does not declare a requirement,
    # so exercise the vanilla path where required_java is known.
    assert run_cli(["doctor", "--provider", "vanilla", "--version", "26.4"]) == 1
    out = capsys.readouterr().out
    assert "problem(s)" in out or "problem" in out


def test_doctor_survives_an_unreachable_provider(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(cli, "find_java", lambda _explicit=None: "java")
    monkeypatch.setattr(cli, "java_major", lambda _java: 21)

    def offline(_url: str, **_kwargs: Any) -> Any:
        raise providers.NetworkError("no route to host")

    monkeypatch.setattr(providers, "get_json", offline)

    # A dead registry is a warning, not a failure: the tool still works offline
    # against a cached jar.
    assert run_cli(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "[warn] provider:paper" in out


def test_doctor_reports_missing_java(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(providers, "get_json", lambda *_a, **_k: {"versions": {}})

    def no_java(_explicit: str | None = None) -> str:
        raise McJigError("no Java runtime found")

    monkeypatch.setattr(cli, "find_java", no_java)

    assert run_cli(["doctor"]) == 1
    assert "[FAIL] java" in capsys.readouterr().out


# -- provision -------------------------------------------------------------


def test_provision_lays_out_a_directory(
    local_provider: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "srv"
    assert run_cli(["provision", "--root", str(root), "--accept-eula"]) == 0

    out = capsys.readouterr().out
    assert "provisioned" in out
    assert "eula      : accepted" in out
    assert (root / "server.jar").exists()
    assert "eula=true" in (root / "eula.txt").read_text(encoding="utf-8")


def test_provision_without_eula_says_so(
    local_provider: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "srv"
    assert run_cli(["provision", "--root", str(root)]) == 0
    assert "not accepted" in capsys.readouterr().out
    assert not (root / "eula.txt").exists()


# -- run -------------------------------------------------------------------


def test_run_without_a_command_is_a_usage_error(
    local_provider: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(["run", "--root", str(tmp_path / "srv")]) == 2
    assert "nothing to run" in capsys.readouterr().err


def test_run_refuses_without_eula(
    local_provider: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run_cli(["run", "--root", str(tmp_path / "srv"), "--", "echo", "hi"])
    assert code == 1
    assert "EULA" in capsys.readouterr().err


# -- report-json -----------------------------------------------------------


def test_report_json_records_the_run(
    local_provider: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The GitHub Action sets its outputs from this file.

    boot/stop are stubbed so this tests the JSON contract itself, without
    needing Minecraft. The report must be written before the wrapped command
    runs, and must survive the command failing — a failing CI job is exactly
    when the ports are worth having.
    """
    import mcjig.server as server_mod

    def fake_start(self):
        self.boot_seconds = 1.234
        return self

    monkeypatch.setattr(server_mod.Server, "start", fake_start)
    monkeypatch.setattr(server_mod.Server, "stop", lambda self, **kw: 0)

    report = tmp_path / "report.json"
    code = run_cli(
        [
            "run",
            "--root",
            str(tmp_path / "srv"),
            "--accept-eula",
            "--report-json",
            str(report),
            "--",
            ps_python(),
            "-c",
            "import sys; sys.exit(0)",
        ]
    )
    assert code == 0

    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["provider"] == "local"
    assert data["address"] == f"127.0.0.1:{data['port']}"
    assert isinstance(data["rcon_port"], int)
    assert data["rcon_port"] != data["port"]
    assert data["boot_seconds"] == 1.234
    assert Path(data["root"]).is_absolute()


def test_report_json_survives_a_failing_command(
    local_provider: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import mcjig.server as server_mod

    monkeypatch.setattr(
        server_mod.Server, "start", lambda self: setattr(self, "boot_seconds", 0.5) or self
    )
    monkeypatch.setattr(server_mod.Server, "stop", lambda self, **kw: 0)

    report = tmp_path / "report.json"
    code = run_cli(
        [
            "run",
            "--root",
            str(tmp_path / "srv"),
            "--accept-eula",
            "--report-json",
            str(report),
            "--",
            ps_python(),
            "-c",
            "import sys; sys.exit(7)",
        ]
    )
    # The wrapped command's exit code is passed through, uncorrupted.
    assert code == 7
    assert report.exists(), "report must be written even when the command fails"
    assert json.loads(report.read_text(encoding="utf-8"))["boot_seconds"] == 0.5


def ps_python() -> str:
    return sys.executable


def test_python_dash_m_works(capsys: pytest.CaptureFixture[str]) -> None:
    """`python -m mcjig` must work as well as the console script.

    It is the fallback people reach for when the shim is not on PATH. Without
    __main__.py the error is "No module named mcjig.__main__", which reads like
    a broken install rather than a missing entry point.
    """
    from mcjig.__main__ import main as module_main

    with pytest.raises(SystemExit) as excinfo:
        module_main(["--version"])
    assert excinfo.value.code == 0
    assert mcjig.__version__ in capsys.readouterr().out


# -- --jar and --plugin -----------------------------------------------------


def test_jar_selects_the_local_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """--jar is the only way to reach the local provider.

    It cannot be a name in PROVIDERS because it needs a path, so the flag is the
    selector. This is the escape hatch for forks, snapshots and offline CI.
    """
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    jar = tmp_path / "custom-server.jar"
    jar.write_bytes(b"PK\x03\x04 pretend jar")

    assert run_cli(["resolve", "--jar", str(jar)]) == 0
    out = capsys.readouterr().out
    assert "provider : local" in out
    assert "custom-server.jar" in out
    # The digest must be of this file, since the cache verifies it on every read.
    import hashlib

    assert hashlib.sha256(jar.read_bytes()).hexdigest() in out


def test_provision_with_jar_stages_plugins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The plugin is the reason to boot a server at all, so it must be staged."""
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    jar = tmp_path / "server.jar"
    jar.write_bytes(b"PK\x03\x04 server")
    plugin = tmp_path / "MyPlugin.jar"
    plugin.write_bytes(b"PK\x03\x04 plugin bytes")
    root = tmp_path / "srv"

    assert (
        run_cli(
            [
                "provision",
                "--jar",
                str(jar),
                "--root",
                str(root),
                "--plugin",
                str(plugin),
            ]
        )
        == 0
    )
    assert (root / "plugins" / "MyPlugin.jar").read_bytes() == plugin.read_bytes()
    assert not (root / "mods").exists()
    assert (root / "server.jar").exists()


@pytest.mark.parametrize("command", ["provision", "run"])
def test_stages_mods_and_plugins_separately(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    monkeypatch.chdir(tmp_path)
    for name in ("server.jar", "Plugin.jar", "Mod.jar", "Another Mod.jar"):
        Path(name).write_bytes(name.encode())

    args = [command, "--jar", "server.jar", "--root", "srv", "--plugin", "Plugin.jar"]
    args += ["--mod", "Mod.jar", "--mod", "Another Mod.jar"]
    if command == "run":
        # Stop at the EULA check, after staging but before starting Java.
        assert run_cli([*args, "--", "echo", "hi"]) == 1
        output = capsys.readouterr()
        assert "eula" in output.err.lower()
        assert "mods: Mod.jar, Another Mod.jar" in output.out
        assert "plugins: Plugin.jar" in output.out
    else:
        assert run_cli(args) == 0

    assert {p.read_bytes() for p in Path("srv/mods").iterdir()} == {b"Mod.jar", b"Another Mod.jar"}
    assert {p.read_bytes() for p in Path("srv/plugins").iterdir()} == {b"Plugin.jar"}


def test_local_without_jar_says_what_is_missing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Naming the missing flag beats an argparse error that lists only paper/vanilla."""
    assert run_cli(["resolve", "--provider", "local"]) == 1
    assert "--jar" in capsys.readouterr().err


def test_jar_that_does_not_exist_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(["resolve", "--jar", str(tmp_path / "nope.jar")]) == 1
    assert "not a file" in capsys.readouterr().err


def test_run_honours_jar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`run` must resolve --jar too.

    This exists because it did not: the flag was wired into resolve, provision
    and versions, but the command people actually use still called
    get_provider(), so --jar was ignored and paper was resolved instead.

    The network is blocked on purpose. With it available, the buggy version
    downloads a real Paper jar and then fails the EULA check exactly like the
    correct version -- the test would pass either way. A ProviderError instead of
    an EULA error is the tell that --jar was ignored.
    """

    def offline(*_args: object, **_kwargs: object) -> object:
        raise providers.ProviderError("offline: no provider should be contacted")

    monkeypatch.setattr(providers, "get_json", offline)
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    jar = tmp_path / "server.jar"
    jar.write_bytes(b"PK\x03\x04 server")
    root = tmp_path / "srv"

    code = run_cli(["run", "--jar", str(jar), "--root", str(root), "--", "echo", "hi"])

    err = capsys.readouterr().err.lower()
    assert code == 1
    assert "eula" in err, f"expected the EULA check, got: {err!r}"
    assert (root / "server.jar").exists()
