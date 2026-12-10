# Launch drafts — do not post without reading

Three drafts, each written for the room it is going into. **Every one of them leads with
the problem, not the project.** A post that opens with "I made a tool" gets read as
self-promotion and earns the response it deserves.

Read the room rules before posting:

- **r/admincraft** — self-promotion requires established participation. Check the
  current rules; a launch post from a brand-new account will be removed.
- **PaperMC forums** — check the "Tools" section rules and whether a thread already
  exists for this problem.
- **Discord** — most dev servers have a `#showcase` or `#tools` channel. Read the pins
  first. One message, no cross-posting every server in one day.
- **Modrinth** — tools listing exists but is for mods/plugins primarily.

Post **one**, wait a week, see what the response tells you, then revise before posting
the next. Sending the same text to five places at once is how a launch reads as spam.

---

## r/admincraft

**Title:** Why do plugin tests pass while the plugin is broken?

> Bukkit's API is easy to mock, so almost everyone tests against mocks. The problem is
> that mocks can't see the things that actually break plugins in production: NMS calls,
> packet handling, world save/load, the scheduler under load.
>
> MockBukkit makes this worse in one specific way — by default, a call to a Bukkit method
> it hasn't implemented *skips the test* rather than failing it
> ([#1668](https://github.com/MockBukkit/MockBukkit/issues/1668)). So a green suite can
> be green because nothing ran.
>
> The usual fix is a CI script that starts a real server, sleeps 30 seconds, hopes, and
> leaves a JVM behind when the job is cancelled.
>
> I got tired of writing that script, so I made it a tool: `mcjig` provisions a
> digest-verified server, waits for the actual `Done (12.3s)!` line instead of sleeping,
> gives your tests RCON and the game port via env vars, and tears it down in a `finally`.
> No Docker, no JVM-specific test framework — `mcjig run -- ./your-tests` works from any
> language.
>
> https://github.com/emperor88mc/mcjig
>
> I'd genuinely like to know how other people here handle this. If you have a bespoke
> CI script that works, what does it do that this doesn't?

---

## PaperMC forums — Tools

**Title:** mcjig — run a real Paper server from CI, wait for actual readiness, tear it down

> Every plugin author eventually writes the same CI script: download a jar, launch it,
> `sleep 30`, run tests, hope, and leave an orphan process behind when the build is
> cancelled.
>
> `mcjig` replaces that with three things that matter:
>
> 1. **Readiness is an event.** It matches Paper's own `Done (Xs)!` line instead of
>    sleeping, so a fast machine is fast and a slow one doesn't flake.
> 2. **Artifacts are content-addressed.** SHA-256 verified on download *and* on every
>    cache hit — a tampered jar is caught, not executed.
> 3. **It works from any language.** `mcjig run -- ./gradlew integrationTest` injects
>    `MCJIG_HOST`, `MCJIG_PORT`, `MCJIG_RCON_PORT`, `MCJIG_RCON_PASSWORD` and runs your
>    command. Or use the pytest fixture if you're in Python.
>
> Paper is supported via the fill v3 API (the old `api.papermc.io/v2` now returns 410,
> which broke a lot of tooling — worth knowing if you maintain anything that still
> points at it).
>
> It refuses to accept the EULA on your behalf, which is one extra flag and, I think, the
> right call.
>
> https://github.com/emperor88mc/mcjig — Apache-2.0. Adapters for Purpur/Fabric/NeoForge
> are the open issues if anyone wants to help.

---

## Discord (Paper / Fabric / NeoForge / Minestom dev servers)

> **mcjig** — run a real server in CI without Docker or a per-plugin test harness.
>
> Matches the server's `Done (Xs)!` line instead of `sleep 30`, so boots are fast and
> don't flake. SHA-256 verified artifacts. `mcjig run -- <your command>` works from any
> language; env vars give you the game port and RCON.
>
> paper + vanilla are supported; Purpur/Fabric/NeoForge are open good-first-issues.
> Apache-2.0. https://github.com/emperor88mc/mcjig
>
> Feedback welcome — especially if you already have a CI setup you're happy with and this
> is worse than it.

---

## Notes to self

- If nobody replies, that is data. The most likely cause is that the README did not
  communicate the problem clearly enough — fix that before posting anywhere else.
- Do not argue with criticism in public. Thank, ask a clarifying question, fix or don't.
- Do not ask for stars. Ever.
