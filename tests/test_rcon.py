from __future__ import annotations

import socket
import struct
import threading

import pytest

from mcjig.errors import RconAuthError
from mcjig.rcon import RconClient


class FakeRcon(threading.Thread):
    """Independent implementation of the server side of RCON.

    Deliberately does not reuse mcjig's encoder — a codec tested only against
    itself proves nothing.
    """

    def __init__(self, password: str, reply: str = "hello") -> None:
        super().__init__(daemon=True)
        self.password = password
        self.reply = reply
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(1)
        self.port = self._sock.getsockname()[1]
        self.seen: list[str] = []

    def run(self) -> None:
        conn, _ = self._sock.accept()
        with conn:
            while True:
                header = conn.recv(4)
                if not header:
                    return
                (length,) = struct.unpack("<i", header)
                blob = b""
                while len(blob) < length:
                    chunk = conn.recv(length - len(blob))
                    if not chunk:
                        return
                    blob += chunk
                request_id, packet_type = struct.unpack("<ii", blob[:8])
                body = blob[8:-2].decode()
                if packet_type == 3:
                    ok = body == self.password
                    out_id = request_id if ok else -1
                    payload = struct.pack("<ii", out_id, 2) + b"\x00\x00"
                    conn.sendall(struct.pack("<i", len(payload)) + payload)
                    if not ok:
                        return
                else:
                    self.seen.append(body)
                    payload = struct.pack("<ii", request_id, 0) + self.reply.encode() + b"\x00\x00"
                    conn.sendall(struct.pack("<i", len(payload)) + payload)

    def stop(self) -> None:
        self._sock.close()


def test_roundtrip_encode_decode() -> None:
    blob = RconClient.encode(7, 2, "list")[4:]
    assert RconClient.decode(blob) == (7, 2, "list")


def test_packet_length_field_is_correct() -> None:
    encoded = RconClient.encode(1, 2, "abc")
    (length,) = struct.unpack("<i", encoded[:4])
    assert length == len(encoded) - 4
    assert encoded.endswith(b"\x00\x00")


def test_authenticates_and_runs_a_command() -> None:
    server = FakeRcon("s3cret", reply="There are 2 of a max of 5 players online")
    server.start()
    try:
        with RconClient("127.0.0.1", server.port, "s3cret", timeout=5) as client:
            out = client.command("list")
        assert out.startswith("There are 2")
        assert server.seen == ["list"]
    finally:
        server.stop()


def test_rejects_a_bad_password() -> None:
    server = FakeRcon("right")
    server.start()
    try:
        with pytest.raises(RconAuthError):
            RconClient("127.0.0.1", server.port, "wrong", timeout=5).connect()
    finally:
        server.stop()
