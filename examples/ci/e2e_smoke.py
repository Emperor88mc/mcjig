"""End-to-end smoke test against a real Minecraft server.

Run by CI as the inner command of `mcjig run`:

    mcjig run --accept-eula --version 1.21.11 -- python examples/ci/e2e_smoke.py

This is a separate file rather than an inline heredoc because a nested
heredoc inside a YAML block scalar is unreadable and fails in ways that take
longer to debug than the test is worth.

What it proves, in order: mcjig provisioned a real jar, the JVM booted it, the
readiness signal fired, RCON accepts our password, and a console command round
trips. Every one of those is a distinct failure mode.
"""

from __future__ import annotations

import os
import sys

from mcjig.rcon import RconClient

REQUIRED = (
    "MCJIG_HOST",
    "MCJIG_PORT",
    "MCJIG_RCON_PORT",
    "MCJIG_RCON_PASSWORD",
    "MCJIG_VERSION",
    "MCJIG_PROVIDER",
)


def main() -> int:
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    if missing:
        print(f"FAIL: not running under mcjig, missing {', '.join(missing)}", file=sys.stderr)
        return 1

    print(f"server : {os.environ['MCJIG_PROVIDER']} {os.environ['MCJIG_VERSION']}")
    print(f"game   : {os.environ['MCJIG_HOST']}:{os.environ['MCJIG_PORT']}")
    print(f"rcon   : port {os.environ['MCJIG_RCON_PORT']}")

    with RconClient(
        "127.0.0.1",
        int(os.environ["MCJIG_RCON_PORT"]),
        os.environ["MCJIG_RCON_PASSWORD"],
        timeout=15.0,
    ) as client:
        listing = client.command("list")
        print(f"list   : {listing.strip()}")
        if "players online" not in listing.lower():
            print("FAIL: 'list' did not return a player count", file=sys.stderr)
            return 1

        # Round-trip something the server has to actually process.
        marker = "mcjig-e2e-ok"
        client.command(f"say {marker}")
        print(f"say    : sent {marker}")

    print("PASS: real server booted, RCON authenticated, commands round-tripped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
