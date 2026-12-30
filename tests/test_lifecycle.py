from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path

import pytest

from mcjig.errors import DirectoryNotOwned, EulaRequired, ServerStartError
from mcjig.providers import LocalProvider
from mcjig.server import MARKER, Server, ServerConfig, free_port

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


def test_log_queries_preserve_unrecognized_lines_and_raw_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = tmp_path / "logs.py"
    lines = [
        "[12:34:56] [Server thread/WARN]: Can't keep up!",
        "    at custom.plugin.Example.run(Example.java:23)",
        "",
        "[worker/ERROR]: Cannot load plugin",
        "[Server thread/INFO]: Done (0.25s)!",
    ]
    script.write_text(f"for line in {lines!r}: print(line)\n", encoding="utf-8")
    server = Server(make_config(tmp_path, monkeypatch, script)).provision()
    server.start()
    try:
        entries = server.logs_matching()
        assert [line.raw for line in entries] == list(server.logs) == server.log_tail() == lines
        assert entries[0].thread == "Server thread"
        assert entries[0].message == "Can't keep up!"
        assert server.has_warning("Can't keep up")
        assert not server.has_warning("Cannot load")
        assert server.logs_matching(level="ERROR") == [entries[3]]
        for line in entries[1:3]:
            assert line.level is line.thread is None
            assert line.message == line.raw
        assert entries[0].at <= entries[-1].at
        assert server.wait_for_log(r"^Done \(", timeout=0) == entries[-1]
        with pytest.raises(TimeoutError) as failure:
            server.wait_for_log("missing event", timeout=0.01)
        assert "missing event" in str(failure.value)
        assert lines[1] in str(failure.value)
        assert lines[-1] in str(failure.value)
    finally:
        server.stop(force=True)


def test_wait_for_new_log_and_clear_on_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    server = Server(config).provision()
    with server:
        server.command("say fixture message")
        line = server.wait_for_log("fixture message", timeout=5)
        assert line.level == "INFO"
        assert line.message == "fixture message"

    with server:
        assert all("fixture message" not in entry.raw for entry in server.logs_matching())


def test_log_queries_share_the_raw_log_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = tmp_path / "burst.py"
    script.write_text(
        "for i in range(4001): print(i)\nprint('[Server thread/INFO]: Done (0.25s)!')\n",
        encoding="utf-8",
    )
    server = Server(make_config(tmp_path, monkeypatch, script)).provision()
    server.start()
    try:
        entries = server.logs_matching()
        assert len(entries) == 4000
        assert entries[0].raw == "2"
        assert [line.raw for line in entries] == list(server.logs)
        assert server.wait_for_log(r"^\d+$", timeout=0) == entries[0]
    finally:
        server.stop(force=True)


def test_stop_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    server = Server(config).provision()
    server.start()
    assert server.stop() == 0
    assert server.stop() == 0


@pytest.fixture
def bind_game_port(tmp_path: Path, fake_server_script: Path) -> Path:
    launcher = tmp_path / "bind_game_port.py"
    launcher.write_text(
        "import runpy, socket\n"
        "from pathlib import Path\n"
        "port = next(line.split('=', 1)[1] for line in "
        "Path('server.properties').read_text().splitlines() if line.startswith('server-port='))\n"
        "with socket.socket() as game:\n"
        "    try:\n"
        "        game.bind(('127.0.0.1', int(port)))\n"
        "    except OSError as error:\n"
        "        print('FAILED TO BIND TO PORT!', error, flush=True)\n"
        "        raise SystemExit(1) from error\n"
        f"runpy.run_path({str(fake_server_script)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    return launcher


def test_automatic_port_is_replaced_after_a_bind_collision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bind_game_port: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = make_config(tmp_path, monkeypatch, bind_game_port)
    with socket.socket() as occupant:
        occupant.bind(("127.0.0.1", 0))
        occupant.listen(1)
        occupied_port = occupant.getsockname()[1]
        allocations = iter([occupied_port])
        monkeypatch.setattr(
            "mcjig.server.free_port", lambda: next(allocations, None) or free_port()
        )
        server = Server(config).provision()
        assert server.port == occupied_port
        try:
            server.start()
            assert server.port != occupied_port
            assert f"server-port={server.port}" in (config.root / "server.properties").read_text(
                encoding="utf-8"
            )
            assert f"retrying after a port conflict on game port {occupied_port}" in caplog.text
            assert "2 of a max of 5" in server.command("list")
        finally:
            server.stop()


def test_fixed_ports_are_reported_when_the_listener_cannot_bind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bind_game_port: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, bind_game_port)
    with socket.socket() as occupant:
        occupant.bind(("127.0.0.1", 0))
        occupant.listen(1)
        config.port = occupant.getsockname()[1]
        config.rcon_port = free_port()
        server = Server(config).provision()
        with pytest.raises(ServerStartError) as failure:
            server.start()
        assert f"game port {config.port}" in str(failure.value)
        assert f"RCON port {config.rcon_port}" in str(failure.value)
        assert "another process" in str(failure.value)


def test_port_retries_stop_at_the_configured_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    launcher = tmp_path / "always_busy.py"
    launcher.write_text("print('Address already in use')\nraise SystemExit(1)\n", encoding="utf-8")
    config = make_config(tmp_path, monkeypatch, launcher)
    config.bind_attempts = 2
    monkeypatch.setattr("mcjig.server.free_port", iter([20001, 20002, 20003, 20004]).__next__)
    server = Server(config).provision()

    with pytest.raises(ServerStartError) as failure:
        server.start()

    assert "game port 20001, RCON port 20002" in str(failure.value)
    assert "game port 20003, RCON port 20004" in str(failure.value)
    assert caplog.text.count("retrying after a port conflict") == 1
    assert server.stop() == 1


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


def test_provision_writes_marker_on_fresh_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    Server(config).provision()
    marker = config.root / MARKER
    assert marker.exists()
    assert "mcjig" in marker.read_text(encoding="utf-8")


def test_failed_provision_leaves_the_root_reusable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    real_copyfile = shutil.copyfile

    def fail(source: object, destination: object) -> None:
        raise OSError("no space left on device")

    monkeypatch.setattr(shutil, "copyfile", fail)
    with pytest.raises(OSError):
        Server(config).provision()

    # The marker is claimed before the copy, so a half-provisioned root is still
    # mcjig's own and can be finished on the next run.
    assert (config.root / MARKER).exists()
    monkeypatch.setattr(shutil, "copyfile", real_copyfile)
    Server(config).provision()


def test_provision_refuses_unmanaged_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    root = tmp_path / "existing-server"
    root.mkdir()
    props = root / "server.properties"
    props.write_text("server-port=25565\n", encoding="utf-8")
    original = props.read_text(encoding="utf-8")
    original_mtime = props.stat().st_mtime_ns

    config = make_config(tmp_path, monkeypatch, fake_server_script, root=root)
    with pytest.raises(DirectoryNotOwned) as excinfo:
        Server(config).provision()
    assert str(root) in str(excinfo.value)
    assert "--adopt" in str(excinfo.value)
    assert props.read_text(encoding="utf-8") == original
    assert props.stat().st_mtime_ns == original_mtime


def test_adopt_takes_over_existing_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    root = tmp_path / "existing-server"
    root.mkdir()
    props = root / "server.properties"
    props.write_text("server-port=25565\nview-distance=10\n", encoding="utf-8")

    config = make_config(tmp_path, monkeypatch, fake_server_script, root=root)
    config.adopt = True
    Server(config).provision()

    marker = root / MARKER
    assert marker.exists()
    assert (root / "server.properties").exists()


def test_second_provision_on_marked_root_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_server_script: Path
) -> None:
    config = make_config(tmp_path, monkeypatch, fake_server_script)
    Server(config).provision()
    Server(config).provision()
    assert (config.root / MARKER).exists()
