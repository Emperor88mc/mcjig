#!/usr/bin/env python3
"""The red half of the demo.

Same plugin, same command, same assertion as the MockBukkit test: after /blindspot demo the plugin
must report finished=true.

Against a real Paper server it reports finished=false. The block write itself lands -- the state is
set before the engine's onPlace hook -- but AsyncCatcher throws inside that hook, the worker thread
dies, and the line that would have set finished=true never runs. A mock has no thread guard and no
engine hooks, so it sees a clean, complete worker.

This script exits 0 when the blind spot reproduces and 1 when it does not, so CI notices if a future
Paper or mcjig release quietly changes the behaviour this demo exists to show.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from mcjig.providers import get_provider
from mcjig.server import Server, ServerConfig

VERSION = "1.21.11"
HERE = Path(__file__).resolve().parent
JAR = HERE / "target" / "blindspot-demo.jar"
ROOT = HERE / ".mcjig" / "server"


def main() -> int:
    if not JAR.is_file():
        print(f"build the plugin first: {JAR} is missing (run: mvn package)", file=sys.stderr)
        return 2

    build = get_provider("paper").resolve(VERSION)
    server = Server(ServerConfig(build=build, root=ROOT, accept_eula=True, plugins=[JAR]))

    print(f"mcjig: booting paper {build.version} ...")
    server.provision()
    server.start()
    try:
        # The world is flat and spawn chunks are not kept loaded, so a chunk has to be pinned
        # before anything can be written to it. Then reset the block: writing the same state twice
        # is a no-op, and a no-op never reaches the engine hook this demo depends on.
        server.command("forceload add 0 0")
        server.command("setblock 0 64 0 minecraft:air")
        server.command("blindspot demo")
        time.sleep(2.0)
        answer = server.command("blindspot check").strip()
        log = "\n".join(server.log_tail(400))
    finally:
        server.stop()

    finished = "finished=true" in answer
    caught = "Asynchronous block" in log

    print(f"real server: {answer}")
    print(f"AsyncCatcher threw: {caught}")
    print()

    if finished:
        print("The bug did not reproduce: a real server let the worker run to completion.")
        print("This demo is only worth keeping while the real server refuses it.")
        return 1

    print("MockBukkit: PASS  - worker reported finished=true")
    print("real server: FAIL  - worker died inside the write; finished=false, half-applied state")
    if not caught:
        print("note: finished=false, but no AsyncCatcher line in the log tail", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())