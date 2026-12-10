---
title: "fix: free_port() is racy under parallel test jobs"
labels: ["bug", "good first issue"]
difficulty: medium
estimate: "2-3 hours"
---

## Goal

`free_port()` binds port 0, reads the number, closes the socket, and returns it. Between
the close and the server's bind, another process can take it. In CI with several jobs on
one runner this fails occasionally with `Address already in use`, and the error surfaces
as an opaque early server exit.

## Why it matters

Flaky infrastructure is worse than slow infrastructure: it trains people to re-run jobs
instead of reading failures.

## Where to work

- `src/mcjig/server.py` — `free_port`, `Server.start`
- `tests/test_lifecycle.py`
- `docs/faq.md`

## Approach

There is no way to reserve a port and hand it to a child process portably. So make the
failure recoverable rather than pretending it cannot happen:

1. Detect the signature in the log (`Address already in use`, `**** FAILED TO BIND TO PORT!`).
2. Retry `start()` with fresh ports, up to N times (default 3).
3. If it still fails, raise with the port numbers and what else might be holding them.
4. Log a warning when a retry happens — silent retries hide a real problem.

Optionally, bias away from collisions by picking random high ports rather than
kernel-assigned ephemeral ones, which lets the OS hand the same port to two processes
that both called `bind(0)` and looked at it.

## Acceptance criteria

- [ ] A bind collision retries with new ports instead of failing the run
- [ ] The retry is visible in output, not silent
- [ ] Persistent failure names the ports and the likely cause
- [ ] Test forces a collision (occupy a port, inject it) and asserts recovery
- [ ] No behaviour change on the happy path

## How to verify

```bash
pytest -q tests/test_lifecycle.py -k port
```

To force it manually, hold a port open and pass it explicitly:

```python
import socket
s = socket.socket(); s.bind(("127.0.0.1", 25565)); s.listen(1)
# then run with --property server-port=25565
```
