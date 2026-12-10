---
title: "feat: better failure diagnosis when a plugin crashes the server"
labels: ["good first issue", "enhancement"]
difficulty: easy-medium
estimate: "2-3 hours"
---

## Goal

When a plugin throws in `onEnable`, the server prints a stack trace and then exits — and
mcjig reports `server exited before becoming ready (exit code 0)`. The exit code is 0,
which is confusing, and the actual cause is 40 lines up in the log tail.

## Why it matters

This is the single most common real-world failure for the target user, and a good error
message here is worth more than any feature.

## Where to work

- `src/mcjig/server.py` — `_raise_from_logs`, `ServerStartError`
- `tests/test_lifecycle.py` — add a fixture server that prints a fake stack trace and exits
- `docs/faq.md`

## Approach

Scan the log tail for known signatures and rewrite the message:

| Signature | Diagnosis |
|---|---|
| `Could not load 'plugins/X.jar'` | the jar is not a valid plugin, or targets another API version |
| `java.lang.NoClassDefFoundError` | missing dependency; check `plugin.yml` `depend:` |
| `UnsupportedClassVersionError` | plugin compiled for a newer JVM than the server runs |
| `java.lang.OutOfMemoryError` | raise `--memory` |
| `Address already in use` | port collision; mcjig picks free ports, so report the port |

Keep the raw tail — never replace evidence with a guess. Add the diagnosis above the tail
and make it clear it is inferred.

## Acceptance criteria

- [ ] At least three signatures recognised and reported clearly
- [ ] The raw log tail is still printed in full
- [ ] The diagnosis is prefixed so it is obviously inferred, not captured
- [ ] Unknown signatures fall back to today's message exactly
- [ ] Tests use a scripted fake server, no network

## How to verify

```bash
pytest -q tests/test_lifecycle.py -k diagnosis
```

Add a fixture that prints a realistic `Could not load` line and assert the message.
