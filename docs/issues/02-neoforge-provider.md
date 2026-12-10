---
title: "adapter: NeoForge provider"
labels: ["adapter", "help wanted"]
difficulty: medium-hard
estimate: "4-6 hours"
---

## Goal

`mcjig run --provider neoforge --version 1.21.11`

## Why it matters

NeoForge is the current Forge lineage and has no test harness at all. Its installer
model differs from Paper's, so this adapter also proves the `Provider` interface is
genuinely general and not Paper-shaped.

## Where to work

- `src/mcjig/providers.py` — `NeoForgeProvider`
- `tests/test_providers.py`, `tests/fixtures/neoforge_*.json`
- `docs/adapter-authoring.md` — add a note if the installer flow needs a helper
- `README.md` — provider table

## Approach

NeoForge publishes an installer jar, not a runnable server jar. Two options:

1. **Install at provision time.** Download the installer, run
   `java -jar installer.jar --installServer`, then launch the produced run script.
   This needs a provisioning hook that the current `Server.provision` does not have —
   worth adding as a generic `Provider.prepare(root)` step.
2. **Find a pre-patched distribution.** Faster if one exists and is versioned sanely;
   check whether the maven publishes a server artifact.

Option 1 is more honest and more useful long-term, and the `prepare` hook it requires is
itself a clean, reviewable change.

## Acceptance criteria

- [ ] `resolve` returns a `Build` with a digest if the maven publishes one
- [ ] Provisioning can produce a launchable server from an installer
- [ ] `mcjig run --provider neoforge --accept-eula -- echo ok` boots
- [ ] Note added to `docs/concepts.md` if a new interface method was introduced

## How to verify

```bash
mcjig resolve --provider neoforge --version 1.21.11
mcjig run --provider neoforge --version 1.21.11 --accept-eula -- echo ok
```

## Note

This one is likely to change `Provider` itself. Open an issue first to agree on the
`prepare` hook shape before writing much code.
