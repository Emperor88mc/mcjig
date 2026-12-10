# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Planned
- Fabric and NeoForge providers (see the `adapter` label)
- Mod deployment path alongside the plugin path
- Optional Docker-isolated execution mode

## [0.1.2] — 2026-12-10

### Fixed
- **The action's declared outputs were never populated.** `action.yml` set
  `value: ${{ steps.run.outputs.address }}` but nothing ever wrote to `$GITHUB_OUTPUT`,
  so `address` and `rcon-port` resolved to empty strings. Any workflow reading them would
  have silently used `""` instead of failing. The action self-test asserts they are
  non-empty, which is what caught it.

### Added
- `mcjig run --report-json PATH` writes a machine-readable record of a run (provider,
  version, build, address, ports, boot time, root). The action sets its outputs from
  this, and the file is written *before* the wrapped command runs, so a failing job still
  records the ports it used.
- `boot-seconds` action output.

## [0.1.1] — 2026-12-10

### Added
- **Composite GitHub Action.** `uses: emperor88mc/mcjig@v1` installs mcjig, a JDK, and
  caches the server jar, so adoption is one workflow step rather than a setup sequence.
  It installs from its own source at the pinned ref, which means it works before the
  package exists on PyPI and the code that runs is exactly the code you pinned.
- `action.yml` exposes `address` and `rcon-port` outputs, and a `root` input.
- `examples/ci/e2e_smoke.py` — a self-contained end-to-end check that verifies
  provisioning, boot, readiness, RCON authentication, and a command round trip.
- `scripts/file_issues.py` files the seeded issues through the REST API when `gh` is
  absent, so contributing does not require that CLI.

### Fixed
- **A relative `--root` made the server jar unreachable.** `start()` runs the JVM with
  `cwd=root`, so a relative root resolved `.mcjig/server/server.jar` *inside*
  `.mcjig/server` and the JVM died with `Unable to access jarfile` before printing a
  single log line. `ServerConfig` now resolves `root` to an absolute path. Caught by
  the end-to-end CI job; local runs all happened to use absolute temp directories.
- The release workflow no longer depends on PyPI publishing, so a tag produces a GitHub
  release even before trusted publishing is configured.

### Changed
- `pytest` runs in CI with `-p no:mcjig`. Loading our own `pytest11` entry point before
  coverage starts made the whole package count as already imported, so coverage
  reported ~35% for code the tests clearly exercise. Real figure is 81%.

## [0.1.0] — 2026-12-10

First release. Everything here is new.

### Added
- `mcjig doctor` — checks Python, Java (including the version a specific Minecraft
  release requires), cache writability, and provider reachability before you waste time.
- `mcjig versions`, `resolve`, `provision`, `run` — the full lifecycle from the CLI.
- `mcjig run -- <command>` — boots a server, injects `MCJIG_HOST`, `MCJIG_PORT`,
  `MCJIG_RCON_PORT`, `MCJIG_RCON_PASSWORD`, `MCJIG_VERSION`, `MCJIG_PROVIDER` into the
  environment, runs your command, and always tears the server down.
- Providers: `paper` (PaperMC fill v3), `vanilla` (Mojang piston-meta), `local` (any jar
  on disk).
- Content-addressed artifact cache with SHA-256/SHA-1 verification on every read,
  not just on download.
- Minimal RCON client, dependency-free.
- pytest plugin with a session-scoped `mc_server` fixture.
- Version parsing that orders `1.21.11` and `26.4` correctly across Minecraft's
  change to date-shaped version numbers.
- `required_java` check, so a Java-25 server on a Java-22 machine fails with a clear
  message instead of an `UnsupportedClassVersionError`.
- Refusal to accept the Minecraft EULA on the operator's behalf.

### Security
- `Cache.fetch` rejects any artifact without a published digest rather than executing
  unverified bytes.
- A cache hit is re-hashed; a tampered or truncated entry is evicted and re-fetched.

### Known limitations
- Plugins are copied into `plugins/`; mod loaders need a different install path and are
  not supported yet.
- The `paper` provider cannot currently pin a *specific* build number, only the newest
  build in the best available channel.
- No Windows-specific CI job yet; the process layer is exercised on Linux and macOS.

[Unreleased]: https://github.com/emperor88mc/mcjig/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.2
[0.1.1]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.1
[0.1.0]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.0
