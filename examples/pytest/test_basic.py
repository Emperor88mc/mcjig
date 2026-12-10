"""Minimal pytest example.

Run it with:

    pip install mcjig pytest
    pytest examples/pytest -v --mcjig-version 1.21.11 --mcjig-accept-eula

The first run downloads ~52 MB; later runs reuse the cache and boot in seconds.
"""

from __future__ import annotations


def test_server_accepts_console_commands(mc_server):
    output = mc_server.command("list")
    assert "players online" in output.lower()


def test_console_output_appears_in_the_log(mc_server):
    marker = "mcjig-example-marker"
    mc_server.command(f"say {marker}")
    # The log pump is asynchronous; give the server a moment to flush.
    for _ in range(50):
        if any(marker in line for line in mc_server.log_tail()):
            break
        import time

        time.sleep(0.1)
    assert any(marker in line for line in mc_server.log_tail())


def test_we_know_what_we_are_running_against(mc_server):
    # Useful pattern: assert on the server version so a suite that depends on
    # version-specific behaviour fails loudly when the default moves.
    assert mc_server.config.build.version


def test_world_is_flat_and_ready(mc_server):
    # The generated config uses minecraft:flat so tests never wait on terrain.
    props = (mc_server.config.root / "server.properties").read_text(encoding="utf-8")
    assert "level-type=minecraft\\:flat" in props
    assert "enable-rcon=true" in props
