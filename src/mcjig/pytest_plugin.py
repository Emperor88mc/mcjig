"""Pytest integration.

    def test_block_placement(mc_server):
        mc_server.command("setblock 0 64 0 minecraft:stone")
        assert "stone" in mc_server.command("data get block 0 64 0")

The fixture is session-scoped: one boot serves the whole suite, because boot
time is the expensive part and a per-test server is a per-test minute.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .providers import get_provider
from .server import Server, ServerConfig


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("mcjig", "real Minecraft server fixture")
    group.addoption(
        "--mcjig-version",
        action="store",
        default=None,
        help="Minecraft version, e.g. 1.21.11 (default: newest stable)",
    )
    group.addoption(
        "--mcjig-provider",
        action="store",
        default="paper",
        choices=["paper", "vanilla"],
        help="server flavour (default: paper)",
    )
    group.addoption(
        "--mcjig-accept-eula",
        action="store_true",
        default=False,
        help="accept https://aka.ms/MinecraftEULA on your own behalf",
    )
    group.addoption("--mcjig-memory", action="store", default="1G")
    group.addoption(
        "--mcjig-root",
        action="store",
        default=None,
        help="server working directory (default: a temp dir)",
    )
    group.addoption(
        "--mcjig-adopt",
        action="store_true",
        default=False,
        help="claim an existing --mcjig-root directory that mcjig did not create",
    )
    group.addoption(
        "--mcjig-plugin",
        action="append",
        default=[],
        metavar="JAR",
        help="plugin jar to stage into plugins/ before boot (repeatable)",
    )


def _config(request: pytest.FixtureRequest) -> ServerConfig:
    provider = get_provider(request.config.getoption("--mcjig-provider"))
    build = provider.resolve(request.config.getoption("--mcjig-version"), allow_alpha=True)
    root = request.config.getoption("--mcjig-root")
    return ServerConfig(
        build=build,
        root=Path(root) if root else Path(request.config.rootpath) / ".mcjig" / "server",
        memory=request.config.getoption("--mcjig-memory"),
        accept_eula=request.config.getoption("--mcjig-accept-eula"),
        plugins=[Path(p) for p in request.config.getoption("--mcjig-plugin")],
        adopt=request.config.getoption("--mcjig-adopt"),
    )


@pytest.fixture(scope="session")
def mc_server(request: pytest.FixtureRequest) -> Server:
    """A running Server with command(), wait_for_log(), logs_matching() and has_warning()."""
    server = Server(_config(request))
    server.provision()
    server.start()
    try:
        yield server
    finally:
        server.stop()
