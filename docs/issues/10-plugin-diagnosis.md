---
title: "feat: diagnose why a plugin failed to load"
labels: ["enhancement", "good first issue"]
difficulty: easy-medium
estimate: "2-3 hours"
---

## Goal

When a plugin throws in `onEnable`, the cause is in the log and the exit code is not.

Current behaviour:

```console
$ mcjig run --plugin build/libs/Broken.jar --accept-eula -- ./test.sh
mcjig: server exited before becoming ready (exit code 0)
  | [Server thread/ERROR]: Error occurred while enabling Broken v1.0
  | java.lang.NoClassDefFoundError: com/example/missing/Thing
  | ...
```

The exit code is reported honestly, but it is often `0`, because the JVM shuts down
cleanly after failing to enable a plugin. The reader gets a number saying "nothing went
wrong" and a stack trace 40 lines down the tail.

## Why it matters

This is the most common real-world failure for the target user: their plugin did not load,
and everything mcjig says is technically true and diagnostically useless.

## Where to work

- `src/mcjig/server.py` - `_raise_from_logs`, `ServerStartError`
- `tests/test_lifecycle.py` - a fixture server that prints a fake stack trace and exits
- `docs/faq.md`

## Approach

Scan the log tail for known signatures and put the diagnosis in the exception message,
keeping the tail as detail:

| Signature | Diagnosis |
|---|---|
| `Could not load 'plugins/X.jar'` | not a valid plugin, or built for another API version |
| `java.lang.NoClassDefFoundError` | a dependency is missing at runtime; check `plugin.yml` `depend:` |
| `UnsupportedClassVersionError` | compiled for a newer JDK than the server runs |
| `Unknown/malformed plugin.yml` | `plugin.yml` missing, or `main:` does not resolve |
| `Address already in use` | the port was taken between choosing and binding it (see #12) |

Name the file and the one-line cause, then say "full log below". A wrong guess is worse
than none: only match unambiguous signatures.

## Tests

One fixture server per signature, asserting the diagnosis is in the message and the tail
is still attached.
