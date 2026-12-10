---
title: "feat: structured log capture (mc_server.logs) instead of a 4000-line deque"
labels: ["enhancement", "help wanted"]
difficulty: medium
estimate: "3 hours"
---

## Goal

`Server.logs` is a `deque(maxlen=4000)` of raw strings. Asserting on server output is
therefore substring matching, which is brittle and version-dependent:

```python
assert any("running the suite" in line for line in mc_server.log_tail())
```

Make the log queryable.

## Where to work

- `src/mcjig/server.py` — add a `LogLine` dataclass and parsing
- `src/mcjig/pytest_plugin.py` — expose a helper
- `tests/test_lifecycle.py`
- `docs/quickstart.md`

## Shape

```python
@dataclass(frozen=True)
class LogLine:
    raw: str
    level: str | None      # INFO, WARN, ERROR
    thread: str | None     # "Server thread"
    message: str           # the part after the prefix
    at: float              # monotonic timestamp
```

```python
mc_server.wait_for_log(r"Done \(")
mc_server.logs_matching(level="ERROR")
mc_server.has_warning("Can't keep up")
```

## Notes

- Minecraft's log format is `[HH:MM:SS] [Thread/LEVEL]: message` but plugin loggers vary
  and some modded servers prefix differently. Parse permissively: if the pattern does not
  match, keep the line with `level=None` and `message=raw`. Never drop a line because it
  did not parse — that turns a parse bug into a mysterious missing log.
- Keep `logs` and `log_tail()` working. This is additive; breaking the existing API for
  a nicety is not worth it.
- `wait_for_log` needs a timeout and a clear failure message that prints the tail.

## Acceptance criteria

- [ ] Unparseable lines are preserved verbatim, not dropped
- [ ] `logs`, `log_tail` unchanged
- [ ] `wait_for_log` raises with the tail on timeout
- [ ] Tests cover a well-formed line, a malformed line, and a timeout

## How to verify

```bash
pytest -q tests/test_lifecycle.py
```

## Why this is labelled help-first-issue

The parsing is trivial; the judgement is in being permissive and never losing data. Good
first PR if you want to make a design call rather than just fill in a function.
