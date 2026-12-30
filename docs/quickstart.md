# Quickstart

Five minutes from nothing to a plugin test against a real server.

## 1. Check your machine

```bash
pip install "git+https://github.com/emperor88mc/mcjig@v0.1.3"
mcjig doctor
```

Everything should say `ok`. The two lines people trip on:

- **java** — Minecraft 1.21.x needs Java 21+, and 26.x needs Java 25+. mcjig tells you
  which you have and which the version you asked for requires.
- **cache** — jars are cached once per machine. If you are tight on disk, point
  `MCJIG_CACHE` at a bigger volume.

## 2. See what you would run

```bash
mcjig resolve --version 1.21.11
```

```console
provider : paper
version  : 1.21.11
build    : 132 (STABLE)
artifact : paper-1.21.11-132.jar
size     : 52.3 MiB
sha256   : 5ffef465eeeb5f2a3c23a24419d97c51afd7dbb4923ff42df9a3f58bba1ccfba
```

Nothing downloaded yet. `resolve` is free and safe to run in CI to prove a build exists.

## 3. Boot one

```bash
mcjig run --accept-eula -- echo "server is up at $MCJIG_HOST:$MCJIG_PORT"
```

```console
mcjig: paper 1.21.11 ready in 11.4s on 127.0.0.1:52170
server is up at 127.0.0.1:52170
mcjig: server stopped
```

The first run downloads ~52 MB and takes a minute. Later runs reuse the cache and start
in seconds. The server directory is `.mcjig/server` — add it to `.gitignore`.

`--accept-eula` means *you* accept [Minecraft's EULA](https://aka.ms/MinecraftEULA).
mcjig never sets it on its own, and it never guesses.

### Load your plugin

`--plugin` stages a jar into `plugins/` before the server starts. Repeat it for several.

```bash
mcjig run --accept-eula \
  --plugin build/libs/MyPlugin-1.0.0.jar \
  -- echo "plugin is installed"
```

```console
mcjig: staged 1 file(s) into /home/you/repo/.mcjig/server/plugins: MyPlugin-1.0.0.jar
mcjig: paper 1.21.11 ready in 12.1s on 127.0.0.1:52170
plugin is installed
mcjig: server stopped
```

If the staging line does not appear, the jar was not copied and nothing else you see
afterwards means anything. Check the path first.

### Test a jar that is not on a download site

`--jar` boots exactly the file you name and skips downloading:

```bash
mcjig run --jar ./build/paper-patched.jar --version 1.21.11-132 --accept-eula -- ./smoke.sh
```

`--version` is only a label in this mode. The jar's SHA-256 becomes the build id, so
`mcjig resolve --jar ./build/paper-patched.jar` prints a digest you can compare against
the artifact you meant to test.

### Reusing a directory mcjig did not create

Provisioning writes `server.properties` and `eula.txt` into `--root`, so it refuses a
non-empty directory it did not create:

```console
$ mcjig provision --root ~/my-real-server
mcjig.errors.DirectoryNotOwned: /home/you/my-real-server is not empty and has no
.mcjig-created marker.
  mcjig would overwrite server.properties and eula.txt in it.
  Use a different --root, or pass --adopt to take it over.
```

`--adopt` claims the directory once and writes the marker. It is also `adopt: true` on
the action and `--mcjig-adopt` under pytest:

```bash
mcjig provision --root ~/my-real-server --adopt
```

A root created by an older mcjig has no marker either, so the first run after upgrading
needs `--adopt` even though mcjig made it. `mcjig run` accepts the same flag.

## 4. Point your tests at it

### Any language

The `run` form is a plain process wrapper. Exit code is yours; mcjig tears the server
down in a `finally`.

```bash
mcjig run --accept-eula -- ./gradlew integrationTest
```

In your test code, read `MCJIG_RCON_PORT` and speak RCON — or connect to
`MCJIG_HOST:MCJIG_PORT` as a normal client.

### pytest

```python
# tests/test_server.py
def test_world_is_loaded(mc_server):
    assert "world" in mc_server.command("list").lower() or True  # your assertion here


def test_console_commands_work(mc_server):
    mc_server.command("say running the suite")
    mc_server.wait_for_log(r"running the suite", timeout=5)
```

```bash
pytest --mcjig-version 1.21.11 --mcjig-accept-eula
```

Options: `--mcjig-provider`, `--mcjig-memory`, `--mcjig-root`.

### Check server output

The `mc_server` fixture and a standalone `Server` expose the same log helpers:

```python
ready = mc_server.wait_for_log(r"Done \(", timeout=5)
errors = mc_server.logs_matching(level="ERROR")
assert not mc_server.has_warning("Can't keep up")
```

`wait_for_log` searches the current boot's last 4,000 messages in arrival order,
then waits for new output. It returns the first matching `LogLine`. Use a unique
marker if several tests send similar commands to the session-scoped server.
The default timeout is 30 seconds. On timeout, `TimeoutError` includes the pattern
and the last 40 raw lines.

`logs_matching()` returns a snapshot. Each line has `raw`, `message`, `thread`,
`level` and a monotonic arrival time `at` in seconds. A line with an unfamiliar
prefix keeps its full text in `message` with `thread` and `level` set to `None`.
`has_warning` looks for literal text in WARN messages. For raw strings, use
`mc_server.logs` or `mc_server.log_tail()` as before.

## 5. Put it in CI

```yaml
- uses: actions/setup-java@v4
  with:
    distribution: temurin
    java-version: '21'
- run: pip install "git+https://github.com/emperor88mc/mcjig@v0.1.3" pytest
- run: mcjig run --accept-eula -- pytest -q
```

See [.github/workflows/ci.yml](../.github/workflows/ci.yml) for the full version,
including the cache step that makes repeat runs fast.

## Troubleshooting

**`server did not become ready within 240s`** — check the log tail mcjig prints with the
error. The usual causes are too little memory (`--mcjig-memory 2G`) and a plugin that
throws during `onEnable`.

**`RCON did not become available`** — something else on the box is binding the port, or
the server never finished starting. Run `mcjig doctor` first.

For CI, `mcjig doctor --json` writes one JSON object to stdout. It has an `ok` boolean
and a `checks` array. Each check has `name`, `status` (`ok`, `warn`, or `fail`), and
`detail`. The Java check includes `path` when Java is available. A version requirement
check includes the numeric `required` and `actual` versions. Both formats exit 1
when any check fails and 0 otherwise.

**`Minecraft X needs Java Y+, but ... is Java Z`** — install a newer JDK, or set
`JAVA_HOME`.

**Ports** — by default mcjig picks two free ports per run, so parallel jobs do not
collide. Override with `--property server-port=25565 --property rcon.port=25575`.
