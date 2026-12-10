---
title: "fix: refuse to take over a directory mcjig did not create"
labels: ["bug", "good first issue"]
difficulty: easy
estimate: "2 hours"
---

The original version of this issue proposed `--keep-world`, on the assumption that a world
was discarded between runs. That assumption was wrong: `--root` points at a persistent
directory and nothing deletes it. `--keep-world` would have been a flag for behaviour that
already happens.

What is actually wrong is the opposite: mcjig writes into a directory it did not create.

## Goal

Refuse to take over a directory mcjig did not make, unless the operator says so.

```console
$ mcjig run --root ~/my-real-server --accept-eula -- ./test.sh
mcjig: /home/you/my-real-server is not empty and has no .mcjig-created marker.
        mcjig would overwrite server.properties and eula.txt in it.
        Use a different --root, or pass --adopt to take it over.
```

## Why it matters

`--root` is one typo away from someone's real server directory, and `provision` rewrites
`server.properties` unconditionally. That silently discards hand-edited config: port
bindings, view distance, whitelist, ops. Losing a live server's config because a test ran
in the wrong directory is not a recoverable mistake.

## Where to work

- `src/mcjig/server.py` - `ServerConfig`, `Server.provision`
- `src/mcjig/cli.py` - `--adopt` on `run` and `provision`
- `tests/test_lifecycle.py`
- `docs/faq.md`

## Behaviour

1. On provision, if `--root` exists and is non-empty and has no `.mcjig-created` marker:
   raise with the explanation above. Write nothing.
2. Otherwise write `.mcjig-created` (containing the version that made it) and continue.
3. `--adopt` writes the marker and continues, so an existing server directory can be
   brought under management deliberately.
4. Consider requiring `--adopt` targets to at least look like a server directory
   (`server.properties` or `eula.txt` present); adopting an arbitrary directory is
   probably a different mistake.

## Tests

- Empty or missing root: provisioned, marker written.
- Non-empty root without a marker: raises, and nothing was modified (assert content and
  mtime of an existing `server.properties`).
- `--adopt`: succeeds, marker written.
- Second run against a marked root: no error.

## Not in scope

Changing what `provision` writes. That is #6.
