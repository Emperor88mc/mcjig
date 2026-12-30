# FAQ

**Is this the same as MockBukkit?**
No, and they are complements. MockBukkit mocks the Bukkit API so you can unit-test
plugin logic fast. mcjig runs a real server so you can integration-test the parts where
the server *is* the thing under test: NMS calls, packet handling, world save/load,
event ordering under a real scheduler. Mock mocks the 90% that is pure; jig the 10%
where the real server bites.

**Does it need Docker?**
No. mcjig spawns a JVM subprocess. That is the whole point — Docker on Windows CI is
often unavailable or slow, and most plugin authors already have a JDK.

**How long does a boot take?**
Warm, roughly 8–15 s on a normal CI runner: `Done (12.345s)!` in the server log is the
authoritative number and mcjig reports it as `boot_seconds`. Cold, add 30–60 s for the
~52 MB download. The cache makes that a one-time cost per machine.

**Can I test against a version that isn't released yet?**
Yes, for versions that have builds. On release day the newest version often has ALPHA
builds only; pass `--allow-alpha` explicitly. Default resolution will never hand you an
ALPHA build you did not ask for.

**Why does it refuse to boot without `--accept-eula`?**
Because `eula=true` is your legal attestation, not the tool's. See
[Concepts §4](concepts.md#4-the-eula-is-not-ours-to-accept).

**Can I run several servers in parallel?**
Yes. Each `Server` reserves a distinct game and RCON port pair for this
process. `free_port()` still closes its probe socket before returning, so
another process can take the number before the child binds. mcjig rechecks
the ports, logs a warning, and retries with a fresh automatic pair. The
default limit is three startup attempts, configurable through
`ServerConfig.bind_attempts`. Explicit ports stay fixed. If startup still
fails, the error lists the port pairs that were tried.

**Does it work with mods, not just plugins?**
Today it deploys jars into `plugins/`. Mod loaders (Fabric, NeoForge) need a different
install path and their own bootstrapping — that is what the
[`adapter` label](https://github.com/emperor88mc/mcjig/labels/adapter) is for. The
`local` provider already lets you point at any server jar you have built.

**Can I use it from Rust / Go / Node?**
Yes. `mcjig run -- <anything>` injects `MCJIG_HOST`, `MCJIG_PORT`,
`MCJIG_RCON_PORT`, `MCJIG_RCON_PASSWORD`, `MCJIG_VERSION`, `MCJIG_PROVIDER` and runs
your command. No Python needed in your test code.

**Does mcjig redistribute Minecraft?**
No. It downloads server software from official sources (PaperMC, Mojang) at runtime and
distributes none of it. It contains no game assets and no decompiled code.

**Why does `mcjig resolve` not download anything?**
So it is free and safe to call in CI to prove a build exists before spending bandwidth.
`provision` and `run` are the commands that fetch.

**My server takes longer than 240 s to start.**
`--ready-timeout 600`. If it needs that long on an idle machine, something else is
wrong; check the log tail mcjig prints with the error.

**Is the world persistent between tests?**
No — by default the server directory is `.mcjig/server`, which is regenerated per run
unless you keep it. Pass `--mcjig-root` to pin a directory you control.

**Why is the default world flat?**
`level-type=minecraft\:flat` generates in a fraction of the time and removes terrain
noise as a source of test flake. Override it with `--property level-type=...`.

**How do I report a security issue?**
See [SECURITY.md](../SECURITY.md). Please do not open a public issue.
