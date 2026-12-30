# Quickstart

Five minutes from nothing to a plugin test against a real server.

## 1. Check your machine

```bash
python -m pip install "https://github.com/Emperor88mc/mcjig/archive/3d8f1c34ee6e40765844da82f19984f2a47ecd74.zip"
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
mcjig run --version 1.21.11 --accept-eula -- python -c "import os; print('server is up at', os.environ['MCJIG_ADDRESS'])"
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
  -- python -c "print('server ready for plugin tests')"
```

```console
mcjig: staged 1 file(s) into /home/you/repo/.mcjig/server/plugins: MyPlugin-1.0.0.jar
mcjig: paper 1.21.11 ready in 12.1s on 127.0.0.1:52170
server ready for plugin tests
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
def test_server_accepts_commands(mc_server):
    assert "players online" in mc_server.command("list").lower()
```

```bash
python -m pip install pytest
python -m pytest tests/test_server.py --mcjig-version 1.21.11 --mcjig-accept-eula
```

This smoke test checks the server console. To test a plugin, add
`--mcjig-plugin path/to/plugin.jar` and assert the response to a command your plugin registers.

## 5. Put it in CI

Save the following as `.github/workflows/server.yml` alongside the test above. Use the EULA
flag only if you accept the [Minecraft EULA](https://aka.ms/MinecraftEULA).
The pytest fixture starts and stops the server, so run pytest directly.

```yaml
name: Server smoke test
on: [push, pull_request]
permissions:
  contents: read
jobs:
  smoke:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - run: python -m pip install "https://github.com/Emperor88mc/mcjig/archive/3d8f1c34ee6e40765844da82f19984f2a47ecd74.zip" pytest
      - run: python -m pytest tests/test_server.py --mcjig-version 1.21.11 --mcjig-accept-eula
```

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
