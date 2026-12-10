---
title: "feat: --keep-world to reuse a server directory between runs"
labels: ["enhancement", "good first issue"]
difficulty: easy-medium
estimate: "2 hours"
---

## Goal

Sometimes the thing under test is persistence: does my plugin's data survive a restart?
Today the only way to check is to boot the server twice by hand.

## Where to work

- `src/mcjig/server.py` — `ServerConfig`, `provision`
- `src/mcjig/cli.py` — `--keep-world` on `run` and `provision`
- `tests/test_lifecycle.py`
- `docs/quickstart.md` / `docs/faq.md`

## Behaviour

- Default: unchanged. mcjig owns the directory and may overwrite it.
- `--keep-world`: never delete the world directory; refuse to start if
  `--root` points at something that does not look like a server directory it created,
  because the alternative is silently reusing someone's real world.

The second point matters more than the flag. A tool that deletes a directory it does not
own is a tool nobody should run. Look for a marker file (e.g. `.mcjig-created`) written
on first provision and refuse if it is absent and the directory is non-empty.

## Acceptance criteria

- [ ] `--keep-world` preserves `world/` across runs
- [ ] A guard refuses to take over a non-empty directory it did not create
- [ ] Default behaviour is byte-identical to today
- [ ] Test: provision, write a marker file into `world/`, re-provision, marker survives

## How to verify

```bash
mcjig provision --version 1.21.11 --root /tmp/w --keep-world
echo hi > /tmp/w/world/marker.txt
mcjig provision --version 1.21.11 --root /tmp/w --keep-world
cat /tmp/w/world/marker.txt   # still there
```

## Note

Do not implement deletion of worlds at all in this PR. Additive behaviour only — a
destructive path needs its own careful review.
