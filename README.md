<div align="center">

# mcjig

**A jig for Minecraft servers.**

Provision, boot, and test a *real* server from CI — in any language, with no Docker required.

[![CI](https://github.com/emperor88mc/mcjig/actions/workflows/ci.yml/badge.svg)](https://github.com/emperor88mc/mcjig/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](pyproject.toml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

</div>

---

## The problem

Minecraft plugins and mods break in ways unit tests cannot see. MockBukkit mocks the
Bukkit API, so it is structurally blind to NMS internals, packet handling, and anything
that only exists once a world is actually loaded — and its unimplemented methods
[skip tests silently by default](https://github.com/MockBukkit/MockBukkit/issues/1668),
so a green run can hide a broken plugin.

The usual answer is a hand-rolled CI script that starts a server, sleeps 30 seconds, hopes,
and leaves an orphaned JVM behind when the job is cancelled. People have been
[asking for something better for years](https://www.spigotmc.org/threads/enterprise-level-plugins-di-lifecycle-management-config-mapping-ci-unit-and-integration-tests.332442/).

`mcjig` is that something better. One command, a real server, a real readiness signal,
clean teardown.

## 30 seconds

```console
$ mcjig run --accept-eula -- ./run-my-tests.sh
mcjig: paper 1.21.11 ready in 11.4s on 127.0.0.1:52170
... your tests, talking to a real server ...
mcjig: server stopped
```

Your command gets the server's coordinates in the environment:

| Variable | Meaning |
|---|---|
| `MCJIG_HOST` / `MCJIG_PORT` | game address |
| `MCJIG_RCON_PORT` / `MCJIG_RCON_PASSWORD` | RCON, already enabled |
| `MCJIG_VERSION` / `MCJIG_PROVIDER` | what you are running against |

No Docker. No wrapper language. If it can read environment variables, it can use mcjig —
Java, Rust, Go, Node, a shell script, anything.

## Test your plugin, not a bare server

A server with nothing installed is not an integration test. Point `--plugin` at your jar
and it is staged into `plugins/` before boot. Repeat the flag for several.

```console
$ mcjig run --accept-eula \
    --plugin build/libs/MyPlugin-1.0.0.jar \
    -- ./gradlew integrationTest
mcjig: staged 1 file(s) into /home/you/repo/.mcjig/server/plugins: MyPlugin-1.0.0.jar
mcjig: paper 1.21.11 ready in 12.1s on 127.0.0.1:52170
```

(the staged path is absolute, because a relative one is useless in CI logs where the
working directory is the thing you are least sure about)

The staging line is the point: a plugin that never loaded looks identical to a plugin
that loaded and did nothing, and you find out from a failing assertion 40 seconds later.
mcjig tells you what it copied, before the boot.

For a server with a mod loader, use [`--mod`](docs/quickstart.md#stage-mods) to
stage jars in `mods/`. Both `provision` and `run` accept multiple mods and plugins.

## Boot a jar you already have

Forks, patched builds, a snapshot from another job — `--jar` boots exactly the file you
name instead of downloading one:

```console
$ mcjig run --jar ./paper-1.21.11-132.jar --version 1.21.11-132 --accept-eula -- ./smoke.sh
mcjig: local 1.21.11-132 ready in 9.8s on 127.0.0.1:52170
```

`--version` only labels the run here; nothing is downloaded either way. Without it the
version reads `custom`.

The jar's SHA-256 becomes the build id, so `mcjig resolve --jar` tells you whether you
are about to test the artifact you think you are. Combine with `--plugin` to test your
plugin against a server build that is not on any download site yet.


## Use it as a GitHub Action

One step instead of a setup dance. The action installs mcjig, a JDK, and caches the
server jar for you.

```yaml
- uses: actions/checkout@v4
- uses: emperor88mc/mcjig@v1
  with:
    version: "1.21.11"
    accept-eula: "true"          # only if you accept https://aka.ms/MinecraftEULA
    command: ./gradlew integrationTest
```

| Input | Default | Meaning |
|---|---|---|
| `command` | *(required)* | Shell command to run once the server is ready |
| `version` | newest stable | Minecraft version |
| `provider` | `paper` | `paper`, `vanilla`, or `local` |
| `accept-eula` | `false` | Your attestation. mcjig never sets it for you |
| `java-version` | `21` | JDK to install |
| `memory` | `1G` | Server heap |
| `root` | `.mcjig/server` | Working directory |
| `ready-timeout` | `300` | Seconds to wait for the readiness line |
| `mcjig-version` | *(source)* | Pin a PyPI version instead of the pinned ref |

Outputs: `address` (`host:port`) and `rcon-port`.

The default installs mcjig from the action's own source at the ref you pinned, so the
code that runs is exactly what you audited — with no PyPI dependency in between. Pinning
`@v1` gets you non-breaking updates; pin a full version or SHA if you want it frozen.

## Install

```bash
pip install "git+https://github.com/emperor88mc/mcjig@v0.1.3"
```

That is the install that works today. A PyPI release is blocked on trusted-publisher setup
at pypi.org, so `pip install mcjig` returns `No matching distribution found` until it lands;
the badge row above deliberately claims nothing about PyPI until then.

No dependencies, so the install is the package and nothing else. `python -m mcjig` works
the same as the `mcjig` command if the console script is not on your PATH.

You need a JDK. Minecraft 1.21.x requires Java 21+; newer versions require Java 25+.
`mcjig doctor` tells you what you have and what a given version needs.

```console
$ mcjig doctor --version 1.21.11
[ok  ] python                 3.13
[ok  ] java                   22 (C:\Program Files\...\java.EXE)
[ok  ] cache                  C:\Users\you\AppData\Local\mcjig (263.6 GiB free)
[ok  ] provider:paper         71 versions reachable
[ok  ] provider:vanilla       104 versions reachable
[ok  ] resolve                paper 1.21.11 build 132 (STABLE)
[ok  ] java for version       1.21.11 needs Java 21+, you have 22

ready
```

## Use it from pytest

```python
def test_my_plugin_registers_its_command(mc_server):
    mc_server.command("say hello")          # real console command, real server
    assert "hello" in "\n".join(mc_server.log_tail())
```

```bash
pytest --mcjig-version 1.21.11 --mcjig-accept-eula \
       --mcjig-plugin build/libs/myplugin.jar
```

`--mcjig-plugin` stages a jar into `plugins/` before boot, so the fixture tests the plugin you
just built rather than a server that happens to be empty. Repeat it for several jars.

The fixture is session-scoped: one boot serves the whole suite, because boot time is the
expensive part and a per-test server is a per-test minute.

## Use it as a library

```python
from mcjig.providers import get_provider
from mcjig.server import Server, ServerConfig

build = get_provider("paper").resolve("1.21.11")
server = Server(ServerConfig(build=build, root=".mcjig/server", accept_eula=True))
server.provision()
server.start()
try:
    print(server.command("list"))
finally:
    server.stop()
```

## Why not just mock?

| | MockBukkit | docker-minecraft-server | **mcjig** |
|---|---|---|---|
| Real server behaviour (NMS, packets, save/load) | ✗ mocked | ✓ | ✓ |
| No Docker required | ✓ | ✗ | ✓ |
| Readiness is an event, not a sleep | — | — | ✓ (`Done (12.3s)!`) |
| Digest-verified artifacts | — | partial | ✓ SHA-256/SHA-1 |
| Usable from a non-JVM test suite | ✗ | — | ✓ |
| Plugin deployed and loaded for you | ✓ | manual | ✓ |
| Clean teardown on failure/cancel | — | — | ✓ |

They are complements, not rivals: mock for the 90% of logic that is pure, jig the 10%
where the server is the thing under test.

See it rather than take our word for it: [examples/mockbukkit-blindspot](examples/mockbukkit-blindspot) is a plugin whose off-thread write passes a MockBukkit test and dies on a real server, with both halves runnable.

## What it refuses to do

- **Accept the EULA for you.** `eula=true` is your attestation, not mcjig's. Pass
  `--accept-eula` if you have accepted [the EULA](https://aka.ms/MinecraftEULA) yourself.
- **Run unverified jars.** Every artifact is checked against a published digest before
  it is used, and re-checked on every cache hit.
- **Ship game assets.** mcjig downloads server software from official sources at runtime;
  it distributes none of it.

## Supported providers

| Provider | Status | Notes |
|---|---|---|
| `paper` | ✅ stable | PaperMC [fill v3 API](https://fill.papermc.io/v3/projects/paper) |
| `vanilla` | ✅ stable | Mojang piston-meta manifest |
| `local` | ✅ stable | any jar you already have — forks, custom builds |
| `fabric` | 🔜 [wanted](https://github.com/emperor88mc/mcjig/issues?q=label%3Aadapter) | needs a loader installer |
| `neoforge` | 🔜 [wanted](https://github.com/emperor88mc/mcjig/issues?q=label%3Aadapter) | needs an installer |
| `folia` | 🔜 wanted | fork detection differs |

Adding a provider is a self-contained ~120-line adapter. See
[docs/adapter-authoring.md](docs/adapter-authoring.md).

## Documentation

- [Quickstart](docs/quickstart.md)
- [Concepts](docs/concepts.md) — why readiness, caching, and adapters work the way they do
- [Writing a provider adapter](docs/adapter-authoring.md) — the best first contribution
- [FAQ](docs/faq.md)
- [Architecture](docs/concepts.md#architecture)

## Contributing

Contributions are genuinely welcome, and the codebase is arranged so that small,
independent contributions are possible. [CONTRIBUTING.md](CONTRIBUTING.md) has the
contributor ladder — what each level requires, and how to climb it.

New to the project? Look for
[`good first issue`](https://github.com/emperor88mc/mcjig/labels/good%20first%20issue).

## License

[Apache-2.0](LICENSE). Not affiliated with Mojang, Microsoft, PaperMC, or the Bukkit
project. "Minecraft" is a trademark of Mojang Synergies AB.
