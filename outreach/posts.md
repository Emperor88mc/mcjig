# Items 2, 4, 6 — the posts, ready to paste

One rule above all: none of these are announcements. Each is written to be posted as an answer to
someone who already has the problem, which is the only kind of promotion this ecosystem tolerates.

## Fix before you post (5 minutes)

The pytest fixture cannot deploy a plugin jar. `pytest_addoption` exposes version, provider,
accept-eula, memory and root — there is no `--mcjig-plugin`, and `_config()` builds `ServerConfig`
without `plugins`. So the documented pytest path works for server-behaviour tests but is useless to
the plugin authors this is aimed at, while the library API (which the demo uses) does support it.

Add `--mcjig-plugin` (action="append") and pass it through to `ServerConfig(plugins=[...])`. Until
that exists, every plugin author who follows the README hits a wall, and the SO answer below has to
use the library API instead of the fixture.

---

## 2. Stack Overflow — the canonical answer

Post against the live "how do I unit test a Spigot/Bukkit plugin" question (there are several; pick
the one with the most views that is not closed as a duplicate). **Disclose authorship in the post** —
SO policy requires it and readers reward it.

> Bukkit plugins need two different kinds of test, and conflating them is why most plugin test
> suites are either useless or unbearable.
>
> **1. Pure logic — mock it.** Anything that takes values and returns values (config parsing,
> cooldown maths, permission rules, message formatting) should be tested with MockBukkit, or with
> plain JUnit and no server at all. Fast, no I/O, runs on every save. This is the 90%.
>
> **2. Engine behaviour — use a real server.** Whether your listener fires, whether the command is
> registered under the name in `plugin.yml`, whether the jar loads at all, whether a block write from
> a background thread throws — none of that exists in a mock. A mock has no engine.
>
> A concrete example of the gap: a plugin that does `block.setType(...)` from a thread it started
> itself. MockBukkit runs it against a `WorldMock` and the test passes. On Paper the write lands, the
> engine's `onPlace` hook then throws `IllegalStateException: Asynchronous block onPlace!`, the
> worker thread dies mid-method, and the plugin is left with a changed world and unchanged state.
> Green tests, broken plugin. (I keep a runnable reproduction of exactly this: the repo is in my
> profile; it is a Maven project with one green mock test and one script that fails on a real
> server.)
>
> For the second kind you need a server, and the useful parts are: a **readiness signal** (not
> `sleep 30`), **clean teardown** (no orphaned JVM when the job is cancelled), and **the plugin
> deployed before boot**. The three ways people do it:
>
> - Testcontainers + `itzg/minecraft-server` — works, requires Docker in CI.
> - Gradle `run-paper` — great for interactive dev, awkward to assert against in CI.
> - A harness that starts the server as a subprocess and hands your tests the coordinates. That is
>   what I built ([mcjig](https://github.com/Emperor88mc/mcjig), disclosure: I maintain it). It boots
>   Paper or vanilla, waits for the server's own `Done (12.3s)!` line, exposes
>   `MCJIG_HOST`/`MCJIG_PORT`/`MCJIG_RCON_PORT`/`MCJIG_RCON_PASSWORD` to your test process, then
>   stops the server.
>
> Rough shape, no Docker:
>
> ```python
> from pathlib import Path
> from mcjig.providers import get_provider
> from mcjig.server import Server, ServerConfig
>
> build = get_provider("paper").resolve("1.21.11")
> server = Server(ServerConfig(
>     build=build,
>     root=Path(".mcjig/server"),
>     accept_eula=True,                      # your attestation, not the tool's
>     plugins=[Path("build/libs/myplugin.jar")],
> ))
> server.provision()
> server.start()
> try:
>     server.command("myplugin reload")
>     assert "reloaded" in server.command("myplugin status")
> finally:
>     server.stop()
> ```
>
> Two things that bite in practice: **chunks are not loaded** just because a world exists (a block
> write to an unloaded chunk does nothing useful — `forceload add 0 0` first), and **writing the same
> block state twice is a no-op**, so a test that passes the first time can pass for the wrong reason
> the second time.
>
> My rule of thumb: if a test can fail in a way a player would notice, it belongs on a real server.
> Everything else belongs in the mock, where it costs 3ms instead of 15 seconds.

Adapt the repo link only if you want; the rest stands on its own even if someone never installs
anything.

---

## 4. PaperMC Discord — `#plugin-dev`, as a reply

Never as a standalone message; both Discords treat that as advertising. Wait for a thread that is
about testing, CI, or "works locally, breaks in production", then:

> The reason mocks miss this: MockBukkit has no engine, so anything that only exists in the engine's
> execution model is invisible — thread checks, chunk loading, `plugin.yml` parsing, listener order.
> I keep a small reproduction of one of those (async block write: passes the mock, dies on Paper with
> `Asynchronous block onPlace!`). If it is useful I can drop the link; otherwise the practical fix is
> to assert in CI against a real server with a readiness signal instead of `sleep 30`.

That is a complete, useful message with no link in it. Offer the link only if someone asks — which
they will, and then it is a request rather than a promotion.

---

## 4b. SpigotMC — "Plugin Development"

SpigotMC tolerates a genuine resource post; it does not tolerate a bare advert in Plugin Development.
Post it as a discussion with the reproduction first:

**Title:** A plugin bug that passes MockBukkit: off-thread block write

> Reproduced this while testing a different idea, and it is a good illustration of where mocks stop.
>
> Plugin does `block.setType(GOLD_BLOCK)` on a thread it started. MockBukkit: test passes. Paper:
> the block changes, then `AsyncCatcher` throws `Asynchronous block onPlace!` inside the engine hook,
> the worker dies, and the plugin is left half-applied — world changed, plugin state not.
>
> Runnable repro (Maven, one green mock test, one script that fails on a real server): <link>
>
> The general lesson is not "mocks bad" — it is that a mock cannot see a bug that lives in the
> engine's execution model. If anyone wants the CI shape for the real-server half, I am happy to
> write it up.

---

## 6. The two author asks

Direct, specific, one ask each, and it is not "please star". Send from a real address, not a form.

### tastybento — author of ASkyBlock / BentoBox

> Subject: One question about how BentoBox is tested across versions
>
> You have shipped a plugin suite across more Minecraft versions than almost anyone, so I would
> rather ask than pitch.
>
> When a new MC version lands, how do you verify BentoBox against a real server before release — a
> staging server you join by hand, or something scripted?
>
> I wrote a harness that boots a real Paper server for tests, signals ready on the server's own
> readiness line, stages the plugin jar, and tears down cleanly (no Docker). It is not trying to
> replace unit tests — the interesting case is exactly the one mocks cannot reach: whether the jar
> loads and behaves on the version it claims to support.
>
> If you would run it once against BentoBox and tell me what breaks, that is worth more to me than
> any number of stars. Repo: https://github.com/Emperor88mc/mcjig
>
> — <your name>

### jaredlll08 — JEI

> Subject: JEI's version matrix — is any of it automated?
>
> JEI is the dependency half the modding ecosystem's dev environments sit on, so your version matrix
> must be the most painful part of a release.
>
> Is any of it automated today, or is it manual launch-per-version?
>
> I built a harness that boots a real Minecraft server headlessly, waits for the actual readiness
> line rather than sleeping, and hands the test process the address and RCON credentials. Paper and
> vanilla work today; Fabric and NeoForge are the next adapters, and I would rather build them
> against your real edge cases than my guesses.
>
> If you have ten minutes to say "this is wrong because X", that is the most useful thing anyone
> could give me right now. https://github.com/Emperor88mc/mcjig
>
> — <your name>

Both are honest asks for criticism, not endorsement. That is why they get answered.