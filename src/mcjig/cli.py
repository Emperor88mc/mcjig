"""Command line interface.

``mcjig run`` is the CI primitive: boot a server, run any command with the
connection details in the environment, then shut the server down. The command
does not have to be Python, or a test suite, or anything in particular.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from . import __version__
from .cache import default_cache_dir
from .errors import McJigError
from .providers import PROVIDERS, LocalProvider, Provider, ProviderError, get_provider
from .server import Server, ServerConfig, find_java, java_major


@dataclass(frozen=True)
class DoctorCheck:
    name: str
    status: Literal["ok", "warn", "fail"]
    detail: str
    path: str | None = None
    required: int | None = None
    actual: int | None = None


def doctor_checks(args: argparse.Namespace) -> list[DoctorCheck]:
    checks = []

    major, minor = sys.version_info[:2]
    if (major, minor) >= (3, 10):
        checks.append(DoctorCheck("python", "ok", f"{major}.{minor}"))
    else:
        checks.append(DoctorCheck("python", "fail", f"{major}.{minor} — mcjig needs 3.10+"))

    local_java = 0
    try:
        java = find_java(args.java)
        local_java = java_major(java)
        checks.append(DoctorCheck("java", "ok", str(local_java), path=str(java)))
    except McJigError as exc:
        checks.append(DoctorCheck("java", "fail", str(exc).splitlines()[0]))

    cache_dir = default_cache_dir()
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(cache_dir).free / (1024**3)
        checks.append(DoctorCheck("cache", "ok", f"{cache_dir} ({free:.1f} GiB free)"))
    except OSError as exc:
        checks.append(DoctorCheck("cache", "fail", f"{cache_dir}: {exc}"))

    for name, cls in PROVIDERS.items():
        try:
            count = len(cls().list_versions())
            checks.append(DoctorCheck(f"provider:{name}", "ok", f"{count} versions reachable"))
        except McJigError as exc:
            checks.append(DoctorCheck(f"provider:{name}", "warn", str(exc).splitlines()[0]))

    if args.version:
        try:
            provider = get_provider(args.provider)
            build = provider.resolve(args.version, allow_alpha=True)
            checks.append(
                DoctorCheck(
                    "resolve",
                    "ok",
                    f"{build.provider} {build.version} build {build.build} ({build.channel})",
                )
            )
            required = provider.required_java(build.version)
            if required:
                checks.append(
                    DoctorCheck(
                        "java for version",
                        "fail" if local_java and local_java < required else "ok",
                        f"{build.version} needs Java {required}+, you have {local_java}",
                        required=required,
                        actual=local_java,
                    )
                )
        except McJigError as exc:
            checks.append(DoctorCheck("resolve", "fail", str(exc).splitlines()[0]))

    return checks


def cmd_doctor(args: argparse.Namespace) -> int:
    checks = doctor_checks(args)
    failures = sum(check.status == "fail" for check in checks)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": failures == 0,
                    "checks": [
                        {key: value for key, value in asdict(check).items() if value is not None}
                        for check in checks
                    ],
                },
                indent=2,
            )
        )
    else:
        labels = {"ok": "ok  ", "warn": "warn", "fail": "FAIL"}
        for check in checks:
            detail = check.detail if check.path is None else f"{check.detail} ({check.path})"
            print(f"[{labels[check.status]}] {check.name:<22} {detail}".rstrip())
        print()
        print("ready" if failures == 0 else f"{failures} problem(s) — fix the FAIL lines above")
    return 0 if failures == 0 else 1


def _provider_from_args(args: argparse.Namespace) -> Provider:
    """The provider these arguments describe.

    "local" is not in PROVIDERS because it cannot be built from a name alone: it
    needs the path of the jar you already have. --jar is what selects it, so
    --provider local without one is a mistake worth naming, rather than an
    argparse error listing only paper and vanilla.
    """
    jar = getattr(args, "jar", None)
    if jar:
        path = Path(jar).expanduser()
        if not path.is_file():
            raise ProviderError(f"--jar {path} is not a file")
        return LocalProvider(path, version=args.version or "custom")
    if args.provider == "local":
        raise ProviderError(
            "--provider local needs --jar PATH: its whole point is to boot a jar you already have"
        )
    return get_provider(args.provider)


def cmd_versions(args: argparse.Namespace) -> int:
    provider = _provider_from_args(args)
    versions = provider.list_versions()
    limit = args.limit or len(versions)
    for version in versions[:limit]:
        print(version)
    return 0


def cmd_resolve(args: argparse.Namespace) -> int:
    provider = _provider_from_args(args)
    build = provider.resolve(args.version, allow_alpha=args.allow_alpha)
    art = build.artifact
    print(f"provider : {build.provider}")
    print(f"version  : {build.version}")
    print(f"build    : {build.build} ({build.channel})")
    print(f"artifact : {art.name}")
    print(f"size     : {(art.size or 0) / 1024 / 1024:.1f} MiB")
    print(f"sha256   : {art.sha256 or '(none published)'}")
    print(f"sha1     : {art.sha1 or '(none published)'}")
    print(f"url      : {art.url}")
    return 0


def cmd_provision(args: argparse.Namespace) -> int:
    provider = _provider_from_args(args)
    build = provider.resolve(args.version, allow_alpha=args.allow_alpha)
    config = ServerConfig(
        build=build,
        root=Path(args.root),
        accept_eula=args.accept_eula,
        memory=args.memory,
        plugins=[Path(p) for p in args.plugin],
        adopt=args.adopt,
    )
    server = Server(config).provision()
    print(f"provisioned {build.provider} {build.version} build {build.build} into {config.root}")
    print(f"jar       : {server.jar} ({server.jar.stat().st_size / 1024 / 1024:.1f} MiB)")
    print(f"eula      : {'accepted' if args.accept_eula else 'not accepted (pass --accept-eula)'}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("mcjig run: nothing to run. Usage: mcjig run [options] -- <command>", file=sys.stderr)
        return 2

    provider = _provider_from_args(args)
    build = provider.resolve(args.version, allow_alpha=args.allow_alpha)
    config = ServerConfig(
        build=build,
        root=Path(args.root),
        accept_eula=args.accept_eula,
        memory=args.memory,
        plugins=[Path(p) for p in args.plugin],
        properties=dict(args.property or []),
        ready_timeout=args.ready_timeout,
        adopt=args.adopt,
    )
    server = Server(config).provision()
    if config.plugins:
        names = ", ".join(p.name for p in config.plugins)
        print(
            f"mcjig: staged {len(config.plugins)} file(s) into {config.root / 'plugins'}: {names}",
            flush=True,
        )
    server.start()
    try:
        return _run_command(server, args, command)
    finally:
        server.stop()
        print("mcjig: server stopped", flush=True)


def _run_command(server: Server, args: argparse.Namespace, command: list[str]) -> int:
    config = server.config
    build = config.build
    booted = f"{server.boot_seconds:.1f}s" if server.boot_seconds is not None else "?"
    print(
        f"mcjig: {build.provider} {build.version} ready in {booted} on {server.address}",
        flush=True,
    )

    # A machine-readable record of the run: wrappers need the ports (the GitHub
    # Action sets its outputs from this), and a failed CI job is much easier to
    # diagnose when the ports it used are on disk. Written before the command
    # runs so the file exists even if the command crashes.
    if args.report_json:
        report = {
            "provider": build.provider,
            "version": build.version,
            "build": build.build,
            "address": server.address,
            "host": "127.0.0.1",
            "port": server.port,
            "rcon_port": server.rcon_port,
            "boot_seconds": server.boot_seconds,
            "root": str(config.root),
        }
        try:
            Path(args.report_json).write_text(json.dumps(report, indent=2), encoding="utf-8")
        except OSError as exc:
            raise McJigError(f"cannot write run report: {exc}") from exc

    env = dict(os.environ)
    env.update(
        MCJIG_ADDRESS=server.address,
        MCJIG_HOST="127.0.0.1",
        MCJIG_PORT=str(server.port),
        MCJIG_RCON_PORT=str(server.rcon_port),
        MCJIG_RCON_PASSWORD=server.rcon_password,
        MCJIG_VERSION=build.version,
        MCJIG_PROVIDER=build.provider,
    )
    return subprocess.call(command, env=env, cwd=args.cwd or None)


def _parse_property(value: str) -> tuple[str, str]:
    key, sep, setting = value.partition("=")
    if (
        not sep
        or not key
        or any(c.isspace() or c in ":\\#!" for c in key)
        or "\n" in setting
        or "\r" in setting
    ):
        raise argparse.ArgumentTypeError("expected a single KEY=VALUE property")
    if key in {"server-port", "rcon.port"}:
        if (
            not setting.isascii()
            or not setting.isdecimal()
            or len(setting) > 5
            or not 1 <= int(setting) <= 65535
        ):
            raise argparse.ArgumentTypeError(f"{key} must be a port from 1 to 65535")
        setting = str(int(setting))
    return key, setting


PROVIDER_CHOICES = sorted(set(PROVIDERS) | {"local"})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcjig",
        description="Provision, boot, and test real Minecraft servers.",
    )
    parser.add_argument("--version", action="version", version=f"mcjig {__version__}")
    sub = parser.add_subparsers(dest="command_name", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--provider", default="paper", choices=PROVIDER_CHOICES)
        p.add_argument("--version", dest="version", default=None, help="Minecraft version")
        p.add_argument(
            "--jar",
            default=None,
            metavar="PATH",
            help="boot this jar instead of downloading one (selects the local provider)",
        )

    doc = sub.add_parser("doctor", help="check this machine can run a server")
    doc.add_argument("--json", action="store_true", help="output a machine-readable report")
    doc.add_argument("--java", default=None, help="path to a java executable")
    doc.add_argument("--provider", default="paper", choices=sorted(PROVIDERS))
    doc.add_argument("--version", dest="version", default=None)
    doc.set_defaults(func=cmd_doctor)

    ver = sub.add_parser("versions", help="list available server versions")
    ver.add_argument("--provider", default="paper", choices=sorted(PROVIDERS))
    ver.add_argument("--limit", type=int, default=0)
    ver.set_defaults(func=cmd_versions)

    res = sub.add_parser("resolve", help="show the build mcjig would use")
    add_common(res)
    res.add_argument("--allow-alpha", action="store_true")
    res.set_defaults(func=cmd_resolve)

    pro = sub.add_parser("provision", help="download and lay out a server dir")
    add_common(pro)
    pro.add_argument("--root", default=".mcjig/server")
    pro.add_argument("--memory", default="1G")
    pro.add_argument("--plugin", action="append", default=[])
    pro.add_argument("--accept-eula", action="store_true")
    pro.add_argument("--allow-alpha", action="store_true")
    pro.add_argument(
        "--adopt",
        action="store_true",
        help="take over an existing directory that mcjig did not create",
    )
    pro.set_defaults(func=cmd_provision)

    run = sub.add_parser("run", help="boot a server, run a command, tear it down")
    add_common(run)
    run.add_argument("--root", default=".mcjig/server")
    run.add_argument("--memory", default="1G")
    run.add_argument("--plugin", action="append", default=[])
    run.add_argument("--property", action="append", type=_parse_property, metavar="KEY=VALUE")
    run.add_argument("--accept-eula", action="store_true")
    run.add_argument("--allow-alpha", action="store_true")
    run.add_argument("--ready-timeout", type=float, default=240.0)
    run.add_argument("--cwd", default=None)
    run.add_argument(
        "--adopt",
        action="store_true",
        help="take over an existing directory that mcjig did not create",
    )
    run.add_argument(
        "--report-json",
        default=None,
        metavar="PATH",
        help="write a JSON record of the run (ports, version, boot time)",
    )
    run.add_argument("command", nargs=argparse.REMAINDER)
    run.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except McJigError as exc:
        print(f"mcjig: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
