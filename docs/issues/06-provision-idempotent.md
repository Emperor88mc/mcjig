---
title: "perf: provision rewrites server.properties on every run"
labels: ["good first issue", "performance"]
difficulty: easy
estimate: "1-2 hours"
---

## Goal

`provision` currently copies the cached jar to `server.jar` on every run where the size
differs, and rewrites `server.properties` unconditionally. On a network filesystem or a
slow Windows disk this is measurable friction, and it also dirties the working directory
in a way that makes `git status` noisy if someone points `--root` inside a repo.

## Where to work

- `src/mcjig/server.py` — `Server.provision`
- `tests/test_lifecycle.py`

## Approach

- Compare digests, not sizes, before copying; skip when identical.
- Write `server.properties` only when the content would change (write to temp, compare,
  replace). This also stops `mtime` churn that confuses dev containers and file watchers.
- Consider hard-linking the cached jar instead of copying when on the same filesystem
  (`os.link`), falling back to copy on `OSError`. This makes provisioning effectively
  free — but see the caveat below.

## Caveat worth thinking about

`server.jar` is in `.gitignore`, but a user pointing `--root` at a tracked directory gets
a dirty tree. Decide whether `provision` should warn when the target is inside a git repo
and not ignored. Do not silently ignore it; a warning is the right weight.

## Acceptance criteria

- [ ] Second `provision` on an unchanged build does no copy and no write
- [ ] Digest comparison, not size comparison
- [ ] Hard-link path works, with a copy fallback, tested on at least one platform
- [ ] A test asserts `server.properties` mtime is unchanged on a no-op provision

## How to verify

```bash
mcjig provision --version 1.21.11 --root /tmp/a
mcjig provision --version 1.21.11 --root /tmp/a    # should be a no-op
pytest -q tests/test_lifecycle.py
```
