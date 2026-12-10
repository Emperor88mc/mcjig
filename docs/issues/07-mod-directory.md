---
title: "feat: deploy mods, not just plugins (fabric/neoforge mod paths)"
labels: ["enhancement", "help wanted"]
difficulty: medium
estimate: "3-4 hours"
---

## Goal

`ServerConfig.plugins` only copies into `plugins/`. Fabric and NeoForge read `mods/`.
Support both without making the caller think about it.

## Why it matters

Every mod loader user hits this immediately, and it is the difference between "works for
Bukkit plugins" and "works for Minecraft".

## Where to work

- `src/mcjig/server.py` — `ServerConfig`, `Server.provision`
- `src/mcjig/cli.py` — `--plugin` / `--mod` flags
- `tests/test_lifecycle.py`
- `docs/quickstart.md`

## Approach

Two options; pick one and justify in the PR.

**A. Provider-declared directory.** Add `Provider.content_dir` (`"plugins"` for Paper,
`"mods"` for Fabric/NeoForge) and have `provision` use it. Clean, but couples the mod
path to the provider rather than the jar.

**B. Keep `plugins` and add `mods`.** Both are copied to their own directory. Simple,
works when a server loads both (some hybrids do), and does not require guessing.

B is probably right: it is boring, and being wrong is cheap. A jar in the wrong directory
is a confusing failure, so consider warning when `plugins/` is empty on a Fabric server.

## Acceptance criteria

- [ ] `--mod path/to/x.jar` places the jar in `mods/`
- [ ] `--plugin` behaviour unchanged
- [ ] `ServerConfig` documents which loaders read which directory
- [ ] Test asserts the file lands in the right place for both flags

## How to verify

```bash
mcjig provision --provider paper --plugin /tmp/fake.jar --root /tmp/a
ls /tmp/a/plugins

pytest -q tests/test_lifecycle.py
```
