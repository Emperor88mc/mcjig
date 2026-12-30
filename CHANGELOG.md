# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **`--adopt`, `--mcjig-adopt` and an `adopt` action input.** `provision` refuses to
  write into a non-empty `--root` that has no `.mcjig-created` marker, so a mistyped
  path can no longer reshape a real server directory. The escape hatch exists on every
  entry point: the CLI, the pytest fixture and the GitHub Action.
- **Ownership marker.** `provision` writes `.mcjig-created` into the root before it
  copies anything, so a run that fails part way can be retried in the same directory
  instead of being locked out of one mcjig created.

### Changed
- **A `--root` created by an older mcjig carries no marker and is treated as
  unmanaged.** Claim it once with `--adopt`, `adopt: true` in the action, or
  `--mcjig-adopt` under pytest.

### Fixed
- **Automatic game and RCON ports are allocated as a reserved pair.** Two
  servers in one process no longer receive the same port, and a port stolen
  after selection is replaced before or after the child reports a bind
  failure.
- **A staged server JAR is reused only when its digest matches the requested
  build.** Two builds can share a byte count, so size alone could keep the
  wrong jar in a reused `--root`.
- **`--property KEY=VALUE` splits on the first equals sign**, rejects invalid
  ports before provisioning, and keeps the child environment, RCON client and
  JSON report on the effective ports. The RCON password stays out of the report.
- **`mcjig run` stops the server if `--report-json` cannot be written**, and
  reports that error before launching the test command.

## [0.1.4] - 2026-12-10

### Added
- **`--mcjig-plugin JAR` on the pytest fixture** (repeatable). The fixture could boot a server but
  not load the plugin under test, so the documented pytest path was useless to plugin authors even
  though `mcjig run --plugin` and the library API both supported it. Jars are staged into
  `plugins/` before boot.

## [0.1.3] — 2026-12-10

### Added
- **`--jar PATH` on `run`, `provision`, `resolve` and `versions`.** Boots a jar you
  already have — a fork, a patched build, a snapshot from another job — instead of
  downloading one. The local provider existed but was unreachable: it needs a path, and
  `PROVIDERS[name]()` takes no arguments, so nothing could select it. `--provider local`
  without `--jar` now says so, rather than failing as an argparse choices error listing
  only paper and vanilla.
- **`jar` and `plugins` inputs on the GitHub Action**, so the same workflows work in CI.
  The `provider` input already advertised `local` and nothing implemented it.
- `run` and `provision` now print what they staged into `plugins/`. A plugin that never
  loaded looks exactly like one that loaded and did nothing.

### Fixed
- **`python -m mcjig` did not work.** There was no `__main__.py`, so the fallback people
  reach for when the console script is not on PATH failed with "No module named
  `mcjig.__main__`", which reads like a broken install.
- **A failed boot reported "exit code None".** The reader thread sees stdout EOF a moment
  before the child is reaped, so `returncode` was still `None` — the one number that
  explains the failure was the one number missing.
- **The Release workflow failed on every tag.** It used a heredoc with its argument
  placed after the terminator, so bash executed `v0.1.2` as a command and the version
  check never ran. The check is now `scripts/check_version_tag.py`. Tags also matched
  `v*`, so the moving `v1` tag started releases; only `v*.*.*` does now.
- **The README told people to run `pip install mcjig`,** which fails: the package is not
  on PyPI. It now names the tag, and says why.
- Three of five README badges rendered as errors (PyPI version, Python versions, and a
  Scorecard badge for a repo that was never in their database). Replaced with claims that
  are checkable in `pyproject.toml`.

### Removed
- The Scorecard workflow. Its image is served from Google's registry, which refuses
  anonymous pulls for OpenSSF's own project. Preserved in
  `docs/archive/scorecard.yml.disabled` with the command to try before re-enabling;
  see `docs/decisions.md`.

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

[Unreleased]: https://github.com/emperor88mc/mcjig/compare/v0.1.3...HEAD
[0.1.3]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.3
[0.1.2]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.2
[0.1.1]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.1
[0.1.0]: https://github.com/emperor88mc/mcjig/releases/tag/v0.1.0
