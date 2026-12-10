"""A minimal RCON client.

RCON is how you talk to a running Minecraft server: four-byte length, then a
packet id, a type, a NUL-terminated payload. Small enough that a dependency
would be more code than the protocol.
"""

from __future__ import annotations

import socket
import struct

from .errors import RconAuthError, RconError

SERVERDATA_AUTH = 3
SERVERDATA_AUTH_RESPONSE = 2
SERVERDATA_EXECCOMMAND = 2

#: Servers split responses at 4096 bytes; a short packet ends the message.
_MAX_PACKET = 4096


class RconClient:
    def __init__(
        self, host: str = "127.0.0.1", port: int = 25575, password: str = "", timeout: float = 10.0
    ) -> None:
        self.host = host
        self.port = port
        self.password = password
        self.timeout = timeout
        self._sock: socket.socket | None = None
        self._next_id = 1

    # -- lifecycle ---------------------------------------------------------
    def connect(self) -> RconClient:
        try:
            self._sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as exc:
            raise RconError(f"cannot connect to RCON at {self.host}:{self.port}: {exc}") from exc
        self._sock.settimeout(self.timeout)
        self._authenticate()
        return self

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def __enter__(self) -> RconClient:
        return self.connect()

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- protocol ----------------------------------------------------------
    @staticmethod
    def encode(request_id: int, packet_type: int, payload: str) -> bytes:
        body = struct.pack("<ii", request_id, packet_type) + payload.encode("utf-8") + b"\x00\x00"
        return struct.pack("<i", len(body)) + body

    @staticmethod
    def decode(blob: bytes) -> tuple[int, int, str]:
        if len(blob) < 10:
            raise RconError(f"short RCON packet: {len(blob)} bytes")
        request_id, packet_type = struct.unpack("<ii", blob[:8])
        payload = blob[8:-2].decode("utf-8", errors="replace")
        return request_id, packet_type, payload

    def _send(self, packet_type: int, payload: str) -> int:
        if self._sock is None:
            raise RconError("not connected")
        request_id = self._next_id
        self._next_id += 1
        self._sock.sendall(self.encode(request_id, packet_type, payload))
        return request_id

    def _recv_packet(self) -> tuple[int, int, str]:
        if self._sock is None:
            raise RconError("not connected")
        header = self._recv_exact(4)
        (length,) = struct.unpack("<i", header)
        if length < 10 or length > _MAX_PACKET * 2:
            raise RconError(f"implausible RCON frame length: {length}")
        return self.decode(self._recv_exact(length))

    def _recv_exact(self, n: int) -> bytes:
        assert self._sock is not None
        buf = b""
        while len(buf) < n:
            chunk = self._sock.recv(n - len(buf))
            if not chunk:
                raise RconError("connection closed by server")
            buf += chunk
        return buf

    def _authenticate(self) -> None:
        self._send(SERVERDATA_AUTH, self.password)
        request_id, packet_type, _ = self._recv_packet()
        # Vanilla answers a failed auth with id -1 and an empty body.
        if request_id == -1 or packet_type != SERVERDATA_AUTH_RESPONSE:
            raise RconAuthError("RCON rejected the password")
        # Note: Source-engine servers follow the auth response with an empty
        # SERVERDATA_RESPONSE_VALUE packet. Minecraft does not, and blocking on
        # a packet that will never arrive stalls every connection until the
        # socket times out. Trust the auth response and move on.

    def command(self, command: str) -> str:
        """Run a console command and return the server's output."""
        self._send(SERVERDATA_EXECCOMMAND, command)
        chunks: list[str] = []
        while True:
            _, packet_type, payload = self._recv_packet()
            if packet_type != 0:
                continue
            chunks.append(payload)
            # A packet shorter than the frame limit is the last one.
            if len(payload.encode("utf-8")) < _MAX_PACKET - 16:
                break
        return "".join(chunks)
