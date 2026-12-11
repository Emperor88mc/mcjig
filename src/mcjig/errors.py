"""Exception types. Every failure a user can hit is one of these, and each
carries a next step rather than only a diagnosis."""

from __future__ import annotations

#: Marker file mcjig writes into a server root it owns. It lives here because
#: DirectoryNotOwned's message names it and the ownership check in server.py
#: has to test the same name.
MARKER = ".mcjig-created"


class McJigError(Exception):
    """Base class for everything mcjig raises deliberately."""


class NetworkError(McJigError):
    """A provider API or artifact download could not be reached."""


class DownloadError(McJigError):
    """An artifact could not be fetched or written to disk."""


class IntegrityError(McJigError):
    """A downloaded artifact did not match its published digest."""


class ProviderError(McJigError):
    """A provider returned something we could not interpret."""


class ChannelNotAllowed(McJigError):
    """The only build available is experimental and was not opted into."""


class EulaRequired(McJigError):
    """Minecraft requires the operator to accept its EULA; mcjig will not do
    it on your behalf."""

    def __init__(self, path: str) -> None:
        self.path = path
        super().__init__(
            "Minecraft's EULA has not been accepted for this server directory.\n"
            f"  Read it:   https://aka.ms/MinecraftEULA\n"
            f"  Accept it: write 'eula=true' to {path}\n"
            "  Or pass --accept-eula to mcjig if you accept it on your own behalf.\n"
            "mcjig will not accept a licence agreement for you."
        )


class JavaTooOld(McJigError):
    """The local JVM cannot run the requested Minecraft version."""


class RconError(McJigError):
    """An RCON connection or command failed."""


class RconAuthError(RconError):
    """RCON rejected the password."""


class DirectoryNotOwned(McJigError):
    """The --root directory exists but mcjig did not create it."""

    def __init__(self, path: str) -> None:
        self.path = path
        super().__init__(
            f"{path} is not empty and has no {MARKER} marker.\n"
            "  mcjig would overwrite server.properties and eula.txt in it.\n"
            "  Use a different --root, or pass --adopt to take it over."
        )


class ServerStartError(McJigError):
    """The server exited or timed out before becoming ready."""

    def __init__(self, message: str, log_tail: list[str] | None = None) -> None:
        self.log_tail = log_tail or []
        tail = "\n".join(f"  | {line}" for line in self.log_tail[-20:])
        super().__init__(f"{message}\n{tail}" if tail else message)
