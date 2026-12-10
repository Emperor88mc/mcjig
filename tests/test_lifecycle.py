from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mcjig.errors import EulaRequired, ServerStartError
from mcjig.providers import LocalProvider
from mcjig.server import Server, ServerConfig

PASSWORD = "test-password"


def make_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    script: Path,
    *,
    accept_eula: bool = True,
    root: Path | None = None,
) -> ServerConfig:
    monkeypatch.setenv("MCJIG_CACHE", str(tmp_path / "cache"))
    jar = tmp_path / "dummy-server.jar"
    jar.write_bytes(b"PK\x03\x04 this is not a real jar, and does not need to be")
    build = LocalProvider(jar).resolve()
    return ServerConfig(
        build=build,
        root=root if root is not None else tmp_path / "srv",
        accept_eula=accept_eula,
        rcon_password=PASSWORD,
        launch_command=[sys.executable, str(script)],
    )


def test_provision_lays_out_a_runnable_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    server = Server(config).provision()

    props = (config.root / "server.properties").read_text(encoding="utf-8")
    assert f"server-port={server.port}" in props
    assert f"rcon.port={server.rcon_port}" in props
    assert f"rcon.password={PASSWORD}" in props
    assert "enable-rcon=true" in props
    # Flat worlds exist so a test suite does not pay for terrain generation.
    assert r"level-type=minecraft\:flat" in props
    assert server.jar.exists()
    assert (config.root / "eula.txt").read_text(encoding="utf-8").count("eula=true") == 1


def test_refuses_to_accept_the_eula_on_the_operators_behalf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script, accept_eula=False)
    server = Server(config).provision()
    with pytest.raises(EulaRequired) as excinfo:
        server.start()
    assert "aka.ms/MinecraftEULA" in str(excinfo.value)
    assert not (config.root / "eula.txt").exists() or "eula=true" not in (
        config.root / "eula.txt"
    ).read_text(encoding="utf-8")


def test_boots_waits_for_ready_and_shuts_down_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    server = Server(config).provision()
    server.start()
    try:
        assert server.boot_seconds == pytest.approx(1.234)
        assert any("Done (" in line for line in server.logs)
        assert any("RCON running" in line for line in server.logs)

        out = server.command("list")
        assert "2 of a max of 5" in out

        unknown = server.command("nonsense")
        assert "Unknown or incomplete command" in unknown
    finally:
        code = server.stop()

    assert code == 0
    assert any("Server stopped" in line for line in server.logs)


def test_stop_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    server = Server(config).provision()
    server.start()
    assert server.stop() == 0
    assert server.stop() == 0


def test_relative_root_becomes_absolute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    """Regression: a relative --root made the jar unreachable.

    start() runs the JVM with cwd=root, so a relative root meant the jar path
    ".mcjig/server/server.jar" was resolved *inside* ".mcjig/server". The JVM
    failed with "Unable to access jarfile". CI found this; local runs used
    absolute temp paths and never hit it.
    """
    monkeypatch.chdir(tmp_path)
    config = make_config(tmp_path, monkeypatch, fake_server_script, root=Path("rel") / "server")
    assert config.root.is_absolute()

    server = Server(config).provision()
    assert server.jar.is_absolute()

    server.start()
    try:
        assert "2 of a max of 5" in server.command("list")
    finally:
        assert server.stop() == 0


def test_reports_the_real_exit_code_when_the_server_dies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: the message said "exit code None".

    _pump sets _exited when the child's stdout reaches EOF, which happens a
    moment before the child is reaped, so proc.returncode was still None. The
    one number that explains why the boot failed was the one number missing.
    """
    script = tmp_path / "dies.py"
    script.write_text("import sys\nsys.exit(7)\n", encoding="utf-8")
    config = make_config(tmp_path, monkeypatch, script)
    server = Server(config).provision()

    with pytest.raises(ServerStartError) as excinfo:
        server.start()
    message = str(excinfo.value)
    assert "exit code 7" in message
    assert "None" not in message
