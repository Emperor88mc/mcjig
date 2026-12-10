# Concepts

Four decisions shape everything else. If you understand these, the code will read as
obvious.

## 1. Readiness is an event, not a duration

Almost every hand-rolled CI script does this:

```bash
java -jar server.jar nogui &
sleep 30   # hope
```

It is slow when the server is fast and flaky when the machine is loaded. Minecraft
already emits the fact you need, exactly once:

```
[12:00:03] [Server thread/INFO]: Done (12.345s)! For help, type "help"
```

`mcjig` matches that line and stops waiting. That is why a warm run reports boot time
instead of a timeout, and why a failing boot fails in seconds rather than at the end of
an arbitrary sleep.

The same idea applies to RCON: `Server.rcon()` retries with a deadline rather than
sleeping a fixed amount, so a slow-but-working server is tolerated and a dead one fails
fast.

## 2. Artifacts are content-addressed

A server jar is 50–60 MB. CI runs it dozens of times a day. Downloading per job is
wasteful; downloading per machine is free.

Objects live at `$MCJIG_CACHE/objects/<sha[0:2]>/<sha>/<name>`. Two consequences:

- A cache hit is re-hashed, not trusted. A tampered or truncated file is detected and
  re-fetched rather than silently producing a bizarre failure twenty seconds into a boot.
- A digest mismatch is a hard error (`IntegrityError`), not a warning. If the bytes do
  not match what the provider published, nothing runs.

`Cache.fetch` refuses an artifact with no digest at all. That is deliberate: "downloaded
something from the internet and executed it" should never be the quiet default.

## 3. Providers are adapters, and that is the extension point

Everything provider-specific lives behind three methods:

```python
class Provider(ABC):
    def list_versions(self) -> list[str]      # newest first
    def resolve(self, version) -> Build        # pick a concrete build
    def required_java(self, version) -> int    # optional, but very much worth having
```

The harness — provisioning, naming a jar `server.jar`, writing `server.properties`,
booting, readiness, RCON, teardown — knows nothing about Paper or Mojang. Adding Folia,
Fabric, or a fork you built yourself means writing one file and registering it in
`PROVIDERS`. No core changes.

`required_java` deserves its own mention. Without it, running a Java-25 server on a
Java-22 machine fails with an `UnsupportedClassVersionError` buried in scrollback.
With it, `doctor` and `start()` say the real problem before spending 52 MB of bandwidth.

### The channel gate

Providers publish builds in channels: `STABLE`, `BETA`, `ALPHA`. On the day a new
Minecraft version ships, ALPHA is often the *only* build that exists — so refusing it
outright would make the tool useless exactly when people most want it.

The compromise: an explicitly requested version may resolve to ALPHA only with
`--allow-alpha`, and default resolution (no version given) silently skips ALPHA-only
versions rather than handing someone a development build they did not ask for.

## 4. The EULA is not ours to accept

`eula=true` in `eula.txt` is an attestation that the operator has accepted
[Minecraft's EULA](https://aka.ms/MinecraftEULA). A tool that writes it for you has
accepted a licence on your behalf.

So `mcjig` writes it only when you pass `--accept-eula`, and otherwise raises
`EulaRequired` with the exact path and the exact URL, and stops. This is friction by
design, and it is the one place where mcjig will not optimise for convenience.

## 5. The thing you test is the thing you installed

`--plugin` copies your jar into `plugins/` before the JVM starts, and prints what it
copied. Both halves matter.

Copying first, because a plugin present after boot is not loaded: Bukkit scans the
directory once during startup. Telling you, because the failure mode of a plugin that
never loaded is identical to the failure mode of a plugin that loaded and did nothing —
an assertion failing two minutes later with no mention of the plugin at all.

The same reasoning is why `--jar` exists. Testing a patched build means testing the
patched build, not whatever the version string resolves to from a download API. The
digest mcjig computes is the one it verifies on read, so the id in the log and the bytes
in the JVM are the same artifact.

## Architecture

```mermaid
flowchart TD
    CLI["cli.py<br/>doctor · versions · resolve<br/>provision · run"]
    Plugin["pytest_plugin.py<br/>mc_server fixture"]
    Server["server.py<br/>Server · ServerConfig<br/>provision · start · stop"]
    Providers["providers.py<br/>Provider ABC<br/>paper · vanilla · local"]
    Cache["cache.py<br/>content-addressed store<br/>digest verify"]
    Rcon["rcon.py<br/>minimal protocol client"]
    Versions["versions.py<br/>1.21.11 and 26.4 in one order"]

    CLI --> Server
    Plugin --> Server
    Server --> Providers
    Server --> Cache
    Server --> Rcon
    Providers --> Cache
    Providers --> Versions

    Providers -.->|"fetch artifact"| Upstream["PaperMC fill v3<br/>Mojang piston-meta"]
    Server -.->|"JVM subprocess"| JVM["real Minecraft server"]
    Rcon -.->|"TCP"| JVM
```

### Boot sequence

```mermaid
sequenceDiagram
    participant U as You
    participant S as Server
    participant C as Cache
    participant P as Provider
    participant J as JVM
    participant R as RCON

    U->>S: start()
    S->>S: check EULA (refuse if unaccepted)
    S->>S: check Java >= required
    S->>P: resolve(version)
    P-->>S: Build(artifact + digest)
    S->>C: fetch(url, digest)
    C->>C: verify sha256, else IntegrityError
    C-->>S: local path
    S->>S: write server.properties
    S->>J: spawn subprocess
    loop read stdout
        J-->>S: log line
        Note over S: match "Done (Xs)!"
    end
    S-->>U: ready (boot_seconds)
    U->>R: command("...")
    U->>S: stop()
    S->>R: "stop"
    J-->>S: exit 0
```

## Why these tradeoffs

**Why not Docker?** Most Minecraft plugin authors have a JVM; many do not have Docker
running on Windows CI. A subprocess is also faster to start and its logs are easier to
attribute. Docker support can be a provider-level choice later, not a requirement.

**Why session-scoped pytest fixture?** Boot is 10–15 s; a suite of 40 tests would spend
10 minutes booting. Tests that need isolation should ask for a fresh `Server` directly
rather than force every test to pay for it.

**Why a `local` provider?** Server flavours in this ecosystem are numerous and
long-tailed. A universal escape hatch is worth more than any fifth built-in adapter —
and when you are developing mcjig itself, it lets the harness be tested without
downloading anything.
