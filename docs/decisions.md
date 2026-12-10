# Decisions

One page of "why not the other thing", so these questions do not get relitigated every
three months.

---

## 2026-12-10 — Build a server test harness, not a mod, plugin, or server

**Chose:** headless provisioning + lifecycle + RCON, exposed as a CLI and a pytest fixture.

**Rejected:** a mod, plugin, modpack, or server implementation.

**Why:** those are consumers of the Minecraft ecosystem. They accrue players, not
dependents, and they cannot produce the kind of small independent task that an outside
contributor can pick up. The program's criteria measure how much *other developers* build
on you, and infrastructure is the only category that generates that.

**Revisit if:** the project hits 20 external contributors and the maintainer path to 200k
downloads looks plausible — at that point breadth might beat depth.

---

## 2026-12-10 — Python, not Java

**Chose:** Python 3.10+, zero runtime dependencies.

**Rejected:** a Java/JUnit-native harness, which would feel more natural to the Bukkit
audience and could publish to Maven Central where plugin authors already look.

**Why:** `mcjig run -- <anything>` is language-agnostic, so the Python core does not
exclude Java users — it just means the tool is not installed as a Gradle plugin. Python
also made the whole harness expressible in ~1,200 lines with no dependencies, which means
a contributor can read all of it in one sitting. That matters more for contribution rate
than native-feeling integration does.

**Cost accepted:** discoverability is harder. Plugin authors look on Maven Central and
Modrinth, not PyPI. Mitigation is the launch posts and the CI template, not a rewrite.

**Revisit if:** Gradle integration turns out to be the actual adoption blocker. A thin
Gradle plugin that shells out to the CLI is the cheap path, not a rewrite in Java.

---

## 2026-12-10 — Subprocess, not Docker

**Chose:** spawn the JVM directly.

**Rejected:** Docker/Testcontainers, which is the obvious prior for "reproducible
integration environment".

**Why:** plugin authors overwhelmingly have a JDK and frequently do not have a working
Docker on Windows CI. A subprocess also attributes logs cleanly and starts faster. Docker
can become an opt-in execution mode later without changing the provider interface.

**Cost accepted:** weaker isolation. A misbehaving plugin can touch the host filesystem.
For a local test server that is an acceptable trade; for untrusted third-party plugins it
is not, and docs say so.

---

## 2026-12-10 — Content-addressed cache with re-verification on read

**Chose:** hash-verify on every read, evict on mismatch, refuse artifacts with no digest.

**Rejected:** trust-on-first-use, and "verify once at download".

**Why:** the tool downloads and executes 50 MB of code from the internet. A cache that is
trusted after the first write turns a one-time verification into a permanent assumption.
The cost is one SHA-256 pass over 52 MB — roughly 100 ms — which is nothing next to a
12-second boot.

**Cost accepted:** some providers publish no digest (Fabric's server-jar endpoint). They
cannot be supported without an explicit decision, which is why the adapter guide makes
that a design question rather than an implementation detail.

---

## 2026-12-10 — Licence: Apache-2.0, DCO rather than CLA

**Chose:** Apache-2.0 with Developer Certificate of Origin sign-off.

**Rejected:** MIT (simpler, more common in this ecosystem) and a CLA.

**Why:** Apache-2.0 carries an explicit patent grant, which is the thing enterprises
check before depending on a tool. A CLA is a paperwork gate that measurably reduces
drive-by contributions; the DCO gives the same provenance guarantee with `git commit -s`.

**Revisit if:** a foundation donation is ever on the table — they will have preferences.

---

## 2026-12-10 — EULA refused by default

**Chose:** never write `eula=true` unless the operator passes `--accept-eula`.

**Rejected:** auto-accepting, which every other tool in this space does.

**Why:** it is a legal attestation that the operator has accepted a licence. A tool that
clicks it for you has accepted a contract on your behalf. The friction is one flag, and
it is the one place where convenience is the wrong optimisation.

**Cost accepted:** every CI snippet has one extra flag, and some users will be annoyed by
it before they are grateful for it.

## 2026-12-10 - Scorecard retired, not fixed

**Chose:** remove the Scorecard workflow and keep the file in `docs/archive/` with the
reason attached.

**Rejected:** leaving it red, or marking it `continue-on-error`.

**Why:** it has never once run. The failure is in the first step, before any of our code:
GitHub pulls `gcr.io/openssf/scorecard-action:v2.4.0` from Google's registry, and that
registry answers `This API method requires billing to be enabled` for OpenSSF's own
project. There is no version bump, pin, or permission that changes an upstream billing
record. `continue-on-error` was the tempting option and the wrong one: it would also
suppress a genuine scorecard failure later, which is the only thing the job exists to
report.

**Cost accepted:** no automated supply-chain score in CI. The public scorecard still
updates weekly at `securityscorecards.dev`, and `docs/archive/scorecard.yml.disabled`
says exactly what to try before re-enabling.
