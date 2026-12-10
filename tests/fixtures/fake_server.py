"""A stand-in server for tests.

It is not Minecraft and does not pretend to be: it speaks the parts of the
contract mcjig actually depends on — the startup log line, a real RCON
socket, and a clean shutdown on ``stop``. Orchestration bugs (lost pipes,
missed readiness signals, leaked processes) show up here without paying 20
seconds of world generation per test.

Driven entirely by the server.properties that mcjig wrote, so it also
verifies that provisioning produced a usable config.
"""

from __future__ import annotations

import socket
import struct
import sys
import time
from pathlib import Path

AUTH, AUTH_RESPONSE, EXEC = 3, 2, 2


def read_properties(path: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    if not path.exists():
        return props
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        props[key.strip()] = value.strip()
    return props


def recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("closed")
        buf += chunk
    return buf


def packet(request_id: int, body: str) -> bytes:
    payload = struct.pack("<ii", request_id, 0) + body.encode() + b"\x00\x00"
    return struct.pack("<i", len(payload)) + payload


def serve(conn: socket.socket, password: str, players: list[str]) -> bool:
    """Handle one client. Returns False when the server should shut down."""
    while True:
        try:
            (length,) = struct.unpack("<i", recv_exact(conn, 4))
            blob = recv_exact(conn, length)
        except (ConnectionError, OSError):
            return True
        request_id, ptype = struct.unpack("<ii", blob[:8])
        body = blob[8:-2].decode("utf-8", errors="replace")

        if ptype == AUTH:
            if body == password:
                header = struct.pack("<ii", request_id, AUTH_RESPONSE) + b"\x00\x00"
                conn.sendall(struct.pack("<i", len(header)) + header)
            else:
                header = struct.pack("<ii", -1, AUTH_RESPONSE) + b"\x00\x00"
                conn.sendall(struct.pack("<i", len(header)) + header)
                return True
            continue

        if ptype == EXEC:
            if body == "stop":
                conn.sendall(packet(request_id, "Stopping the server"))
                print("[Server thread/INFO]: Stopping server", flush=True)
                time.sleep(0.05)
                return False
            if body == "list":
                names = " ".join(players)
                conn.sendall(
                    packet(
                        request_id,
                        f"There are {len(players)} of a max of 5 players online: {names}",
                    )
                )
            elif body.startswith("say "):
                conn.sendall(packet(request_id, ""))
                print(f"[Server thread/INFO]: {body[4:]}", flush=True)
            else:
                conn.sendall(packet(request_id, f"Unknown or incomplete command: {body}"))
    return True


def main() -> int:
    props = read_properties(Path("server.properties"))
    port = int(props.get("rcon.port", "25575"))
    password = props.get("rcon.password", "")
    game_port = int(props.get("server-port", "25565"))

    print("[Server thread/INFO]: Starting minecraft server version 1.21.11", flush=True)
    print(f"[Server thread/INFO]: Starting Minecraft server on *:{game_port}", flush=True)
    time.sleep(0.15)
    print('[Server thread/INFO]: Preparing level "world"', flush=True)
    time.sleep(0.15)

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    listener.listen(5)
    listener.settimeout(0.2)

    print(f"[Server thread/INFO]: RCON running on 0.0.0.0:{port}", flush=True)
    print('[Server thread/INFO]: Done (1.234s)! For help, type "help"', flush=True)

    while True:
        try:
            conn, _ = listener.accept()
        except TimeoutError:
            continue
        conn.settimeout(5.0)
        try:
            keep_running = serve(conn, password, ["alice", "bob"])
        finally:
            conn.close()
        if not keep_running:
            break

    listener.close()
    time.sleep(0.05)
    print("[Server thread/INFO]: Server stopped", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
