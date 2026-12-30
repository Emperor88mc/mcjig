"""Server lifecycle: provision a directory, boot a JVM, wait until it is
actually ready, hand you RCON, and shut it down without leaving a stray
process behind.

The readiness signal matters more than it looks. Sleeping for 30 seconds and
hoping is why integration suites are slow and flaky; Paper prints
``Done (12.345s)!`` exactly once, and that is a fact you can wait on.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from .cache import Cache
from .errors import (
    MARKER,
    DirectoryNotOwned,
    EulaRequired,
    JavaTooOld,
    RconError,
    ServerStartError,
)
from .providers import Build, get_provider
from .rcon import RconClient

DONE_RE = re.compile(r"Done \((?P<seconds>[0-9.]+)s\)!")
EULA_RE = re.compile(r"(?i)you need to agree to the eula")
BIND_FAILURE_RE = re.compile(r"failed to bind to port|address already in use", re.IGNORECASE)
JAVA_MAJOR_RE = re.compile(r'version "(?P<v>[0-9]+)(?:\.(?P<rest>[0-9._]+))?"')
LOG_RE = re.compile(
    r"^(?:\[\d{2}:\d{2}:\d{2}\] )?\[([^\]]+)/(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\]: ?(.*)$"
)
logger = logging.getLogger(__name__)

DEFAULT_PROPERTIES: dict[str, str] = {
    "online-mode": "false",
    "enable-rcon": "true",
    "spawn-protection": "0",
    "max-players": "5",
    "view-distance": "4",
    "simulation-distance": "4",
    "sync-chunk-writes": "false",
    # A flat world generates in a fraction of the time and has no terrain
    # noise to make a test's timing depend on the seed.
    "level-type": r"minecraft\:flat",
    "generate-structures": "false",
}


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def find_java(explicit: str | None = None) -> str:
    if explicit:
        return explicit
    env = os.environ.get("JAVA_HOME")
    if env:
        candidate = Path(env) / "bin" / ("java.exe" if os.name == "nt" else "java")
        if candidate.exists():
            return str(candidate)
    found = shutil.which("java")
    if not found:
        raise JavaTooOld(
            "no Java runtime found. Install a JDK (Temurin 21+ is a safe choice) "
            "or point JAVA_HOME at one."
        )
    return found


def java_major(java: str) -> int:
    try:
        proc = subprocess.run(
            [java, "-version"],
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise JavaTooOld(f"could not run {java}: {exc}") from exc
    blob = f"{proc.stderr}\n{proc.stdout}"
    m = JAVA_MAJOR_RE.search(blob)
    if not m:
        raise JavaTooOld(f"could not determine the Java version from: {blob.strip()}")
    major = int(m.group("v"))
    # 1.8.0_301 -> 8
    if major == 1 and m.group("rest"):
        return int(m.group("rest").split(".")[0])
    return major


@dataclass(frozen=True)
class LogLine:
    """A console line timestamped when the server reader received it."""

    raw: str
    level: str | None
    thread: str | None
    message: str
    at: float

    @classmethod
    def parse(cls, raw: str) -> LogLine:
        at = time.monotonic()
        match = LOG_RE.match(raw)
        if not match:
            return cls(raw, None, None, raw, at)
        thread, level, message = match.groups()
        return cls(raw, level, thread, message, at)


@dataclass
class ServerConfig:
    """Everything that shapes one server instance."""

    build: Build
    root: Path
    memory: str = "1G"
    port: int | None = None
    rcon_port: int | None = None
    rcon_password: str = "mcjig"
    accept_eula: bool = False
    java: str | None = None
    properties: dict[str, str] = field(default_factory=dict)
    plugins: list[Path] = field(default_factory=list)
    extra_args: list[str] = field(default_factory=list)
    ready_timeout: float = 240.0
    stop_timeout: float = 30.0
    #: Override the JVM argv entirely — for custom flags, wrapper scripts, or
    #: a non-JVM server. When set, Java checks are skipped and this argv is
    #: executed as-is.
    launch_command: list[str] | None = None
    #: Maximum startup attempts after a listener reports a port conflict.
    bind_attempts: int = 3
    #: Take over an existing directory that mcjig did not create.
    adopt: bool = False

    def __post_init__(self) -> None:
        if self.bind_attempts < 1:
            raise ValueError("bind_attempts must be at least 1")
        # Resolve to an absolute path immediately. start() runs the JVM with
        # cwd=root, so a relative root turns the jar path into
        # ".mcjig/server/server.jar" evaluated *inside* ".mcjig/server" — the
        # JVM then fails with "Unable to access jarfile". Absolute paths keep
        # the two independent. Caught by CI, not by local runs, because local
        # runs happened to use absolute temp directories.
        self.root = Path(self.root).resolve()


class Server:
    def __init__(self, config: ServerConfig) -> None:
        self.config = config
        self.port = config.port or free_port()
        self.rcon_port = config.rcon_port or free_port()
        self.logs: deque[str] = deque(maxlen=4000)
        self._lines: deque[LogLine] = deque(maxlen=self.logs.maxlen)
        self._log_changed = threading.Condition()
        self._proc: subprocess.Popen[str] | None = None
        self._ready = threading.Event()
        self._exited = threading.Event()
        self._reader: threading.Thread | None = None
        self.boot_seconds: float | None = None

    # -- provisioning ------------------------------------------------------
    @property
    def jar(self) -> Path:
        return self.config.root / "server.jar"

    @property
    def eula_path(self) -> Path:
        return self.config.root / "eula.txt"

    def provision(self) -> Server:
        root = self.config.root
        root.mkdir(parents=True, exist_ok=True)
        self._check_ownership(root)
        # Claim the directory before anything is written to it. If the download
        # or the copy fails part way, the next run must still be able to finish
        # in the same root instead of being told it does not own it.
        self._write_marker()

        artifact = self.config.build.artifact
        cache = Cache()
        if artifact.local_path is not None:
            source = Path(artifact.local_path)
        else:
            source = cache.fetch(
                artifact.url,
                artifact.name,
                sha256=artifact.sha256,
                sha1=artifact.sha1,
            )
        if self.jar.exists() and self.jar.stat().st_size == source.stat().st_size:
            pass  # already provisioned; keep it, it is content-addressed upstream
        else:
            shutil.copyfile(source, self.jar)

        if self.config.accept_eula:
            self._write_eula(True)

        self._write_server_properties()

        if self.config.plugins:
            plugin_dir = root / "plugins"
            plugin_dir.mkdir(exist_ok=True)
            for plugin in self.config.plugins:
                shutil.copyfile(plugin, plugin_dir / Path(plugin).name)
        return self

    def _check_ownership(self, root: Path) -> None:
        marker = root / MARKER
        if marker.exists():
            return
        if any(root.iterdir()):
            if not self.config.adopt:
                raise DirectoryNotOwned(str(root))
            return

    def _write_marker(self) -> None:
        (self.config.root / MARKER).write_text(
            f"Created by mcjig {__version__}\n", encoding="utf-8"
        )

    def _write_server_properties(self) -> None:
        props = dict(DEFAULT_PROPERTIES)
        props.update(
            {
                "server-port": str(self.port),
                "rcon.port": str(self.rcon_port),
                "rcon.password": self.config.rcon_password,
            }
        )
        props.update(self.config.properties)
        self._write_properties(props)

    def _write_eula(self, accepted: bool) -> None:
        self.eula_path.write_text(
            "# Written by mcjig. The flag below is only set when the operator\n"
            "# passed --accept-eula, i.e. accepted https://aka.ms/MinecraftEULA\n"
            "# on their own behalf. mcjig does not accept licences for you.\n"
            f"eula={'true' if accepted else 'false'}\n",
            encoding="utf-8",
        )

    def _write_properties(self, props: dict[str, str]) -> None:
        lines = ["# Generated by mcjig. Edit mcjig's config, not this file."]
        lines += [f"{k}={v}" for k, v in sorted(props.items())]
        (self.config.root / "server.properties").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    # -- lifecycle ---------------------------------------------------------
    def _check_eula(self) -> None:
        if self.config.accept_eula:
            self._write_eula(True)
            return
        text = (
            self.eula_path.read_text(encoding="utf-8", errors="replace")
            if self.eula_path.exists()
            else ""
        )
        if "eula=true" in text.replace(" ", "").lower():
            return
        raise EulaRequired(str(self.eula_path))

    def _check_java(self) -> None:
        java = find_java(self.config.java)
        major = java_major(java)
        required = self.required_java()
        if required and major < required:
            raise JavaTooOld(
                f"Minecraft {self.config.build.version} needs Java {required}+, "
                f"but {java} is Java {major}. Install a newer JDK or set JAVA_HOME."
            )

    def required_java(self) -> int | None:
        try:
            return get_provider(self.config.build.provider).required_java(self.config.build.version)
        except Exception:
            return None

    def start(self) -> Server:
        self._check_eula()
        if self.config.launch_command:
            cmd = list(self.config.launch_command)
        else:
            self._check_java()
            java = find_java(self.config.java)
            cmd = [
                java,
                f"-Xmx{self.config.memory}",
                f"-Xms{self.config.memory}",
                "-jar",
                str(self.jar),
                "nogui",
                *self.config.extra_args,
            ]

        attempted: list[tuple[str, str]] = []
        properties = self.config.properties
        for attempt in range(1, self.config.bind_attempts + 1):
            game_port = properties.get("server-port", str(self.port))
            rcon_port = properties.get("rcon.port", str(self.rcon_port))
            attempted.append((game_port, rcon_port))
            try:
                self._start_once(cmd)
                return self
            except ServerStartError as failure:
                if not any(BIND_FAILURE_RE.search(line) for line in failure.log_tail):
                    raise
                self.stop(force=True)
                if attempt == self.config.bind_attempts or not self._replace_ports(attempted):
                    ports = "; ".join(
                        f"game port {game}, RCON port {rcon}" for game, rcon in attempted
                    )
                    raise ServerStartError(
                        f"server could not bind ({ports}). Check whether another process is using "
                        "one of these ports. Free any explicitly set port or select another.",
                        failure.log_tail,
                    ) from failure
                logger.warning(
                    "retrying after a port conflict on game port %s or RCON port %s "
                    "(attempt %d of %d)",
                    game_port,
                    rcon_port,
                    attempt + 1,
                    self.config.bind_attempts,
                )
                self._write_server_properties()
        raise AssertionError("bind_attempts must be positive")

    def _replace_ports(self, attempted: list[tuple[str, str]]) -> bool:
        properties = self.config.properties
        replace_game = not self.config.port and "server-port" not in properties
        replace_rcon = not self.config.rcon_port and "rcon.port" not in properties
        if not (replace_game or replace_rcon):
            return False

        excluded = {port for attempt in attempted for port in attempt}
        game, rcon = self.port, self.rcon_port
        # Port zero can return an earlier choice. Bound selection as well as startup.
        for _ in range(20):
            candidate = free_port()
            if str(candidate) in excluded:
                continue
            if replace_game:
                game = candidate
                replace_game = False
            else:
                rcon = candidate
                replace_rcon = False
            excluded.add(str(candidate))
            if not (replace_game or replace_rcon):
                self.port, self.rcon_port = game, rcon
                return True
        return False

    def _start_once(self, cmd: list[str]) -> None:
        with self._log_changed:
            self.logs.clear()
            self._lines.clear()
        self._ready.clear()
        self._exited.clear()

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self._proc = subprocess.Popen(
            cmd,
            cwd=str(self.config.root),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=creationflags,
        )
        self._reader = threading.Thread(target=self._pump, name="mcjig-log", daemon=True)
        self._reader.start()

        deadline = time.monotonic() + self.config.ready_timeout
        while time.monotonic() < deadline:
            if self._ready.wait(timeout=0.2):
                self.boot_seconds = self._elapsed
                return
            if self._exited.is_set():
                self._raise_from_logs()
        self.stop(force=True)
        raise ServerStartError(
            f"server did not become ready within {self.config.ready_timeout:.0f}s",
            list(self.logs),
        )

    _elapsed: float = 0.0

    def _pump(self) -> None:
        assert self._proc is not None and self._proc.stdout is not None
        for line in self._proc.stdout:
            line = line.rstrip("\n")
            entry = LogLine.parse(line)
            with self._log_changed:
                self.logs.append(line)
                self._lines.append(entry)
                self._log_changed.notify_all()
            if EULA_RE.search(line):
                self._exited.set()
            m = DONE_RE.search(line)
            if m:
                self._elapsed = float(m.group("seconds"))
                self._ready.set()
        self._exited.set()

    def _raise_from_logs(self) -> None:
        tail = list(self.logs)
        if any(EULA_RE.search(line) for line in tail):
            raise EulaRequired(str(self.eula_path))
        # _pump sets _exited on stdout EOF, which happens a moment before the
        # process is reaped -- so returncode is still None here and the error
        # said "exit code None", which tells the user nothing. Wait for the
        # actual status; the process has already closed its output, so this is
        # bounded in practice and capped regardless.
        code: int | None = None
        if self._proc is not None:
            try:
                code = self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                code = self._proc.returncode
        raise ServerStartError(f"server exited before becoming ready (exit code {code})", tail)

    def wait_ready(self, timeout: float | None = None) -> bool:
        return self._ready.wait(
            timeout=timeout if timeout is not None else self.config.ready_timeout
        )

    # -- interaction -------------------------------------------------------
    def rcon(self, *, timeout: float = 15.0) -> RconClient:
        deadline = time.monotonic() + timeout
        last: Exception | None = None
        while time.monotonic() < deadline:
            try:
                return RconClient(
                    "127.0.0.1", self.rcon_port, self.config.rcon_password, timeout=10.0
                ).connect()
            except RconError as exc:
                last = exc
                time.sleep(0.25)
        raise RconError(f"RCON did not become available on port {self.rcon_port}: {last}")

    def command(self, cmd: str) -> str:
        with self.rcon() as client:
            return client.command(cmd)

    # -- shutdown ----------------------------------------------------------
    def stop(self, *, force: bool = False) -> int | None:
        proc = self._proc
        if proc is None:
            return None
        if proc.poll() is not None:
            return proc.returncode
        if not force:
            try:
                with self.rcon(timeout=5.0) as client:
                    client.command("stop")
            except RconError:
                try:
                    if proc.stdin:
                        proc.stdin.write("stop\n")
                        proc.stdin.flush()
                except OSError:
                    pass
        try:
            proc.wait(timeout=self.config.stop_timeout if not force else 10)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
        if self._reader is not None:
            self._reader.join(timeout=5)
        return proc.returncode

    def __enter__(self) -> Server:
        return self.start()

    def __exit__(self, *exc: object) -> None:
        self.stop()

    @property
    def address(self) -> str:
        return f"127.0.0.1:{self.port}"

    def log_tail(self, n: int = 40) -> list[str]:
        with self._log_changed:
            return list(self.logs)[-n:]

    def logs_matching(self, *, level: str | None = None) -> list[LogLine]:
        """Snapshot the current boot's retained lines in arrival order."""
        with self._log_changed:
            return [line for line in self._lines if level is None or level == line.level]

    def has_warning(self, text: str) -> bool:
        """Look for a literal substring in WARN messages only."""
        return any(text in line.message for line in self.logs_matching(level="WARN"))

    def wait_for_log(self, pattern: str, *, timeout: float = 30.0) -> LogLine:
        """Search retained and incoming messages for a regex, returning the first match."""
        regex = re.compile(pattern)
        deadline = time.monotonic() + timeout
        last = None
        while True:
            # Use identity: consecutive identical messages can have the same timestamp.
            # Snapshot only new entries and run caller-supplied regexes outside the lock.
            with self._log_changed:
                pending = []
                for line in reversed(self._lines):
                    if line is last:
                        break
                    pending.append(line)
                if pending:
                    last = pending[0]
            for line in reversed(pending):
                if regex.search(line.message):
                    return line

            with self._log_changed:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                if not self._lines or self._lines[-1] is last:
                    self._log_changed.wait(remaining)

        tail = "\n".join(self.log_tail())
        raise TimeoutError(f"no log message matched {pattern!r} within {timeout:g}s\n{tail}")
