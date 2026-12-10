# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Use GitHub's private vulnerability reporting:
[Security → Report a vulnerability](https://github.com/emperor88mc/mcjig/security/advisories/new)

Include what you did, what happened, and what you expected. A proof of concept helps a
great deal; a description is enough to start.

You can expect an acknowledgement within **72 hours** and an assessment within a week.
Credit will be given in the advisory unless you prefer otherwise.

## Supported versions

The latest minor release receives security fixes. While the project is pre-1.0, that
means the latest `0.x` release only.

## What counts as a security issue here

mcjig downloads and executes server software, so the supply chain is the interesting
surface:

- **Bypassing digest verification.** `Cache.fetch` must never use an artifact whose
  bytes do not match the published digest. A path that skips this is critical.
- **Trust-on-first-use.** A cache entry that is trusted on the second read without being
  re-hashed is a vulnerability, not an optimisation.
- **Path traversal** in artifact names or plugin filenames, letting a malicious provider
  response write outside the cache or server directory.
- **Credential leakage.** The RCON password is written to `server.properties` in plain
  text because Minecraft requires it, but it must not appear in logs, error messages, or
  process listings beyond what the JVM itself does.
- **Arbitrary command execution** from provider-controlled data — for example a version
  string reaching a shell.

## What does not count

- Running an untrusted plugin or mod you were given. That is the point of the tool; mcjig
  sandboxes nothing and never claimed to.
- `online-mode=false` in the generated `server.properties`. That is deliberate for local
  test servers and is never reachable from outside `127.0.0.1` in a correctly configured
  CI job.
- Denial of service from a server you started yourself with `--memory 8G`.

## Supply-chain posture

- Every GitHub Action is pinned by commit SHA, not by tag.
- Dependabot is enabled for pip and GitHub Actions.
- OpenSSF Scorecard runs weekly.
- Releases are published to PyPI via trusted publishing (OIDC), with no long-lived token
  in the repository.
- The Python package has **zero runtime dependencies**, which keeps the dependency graph
  small enough to actually audit.
