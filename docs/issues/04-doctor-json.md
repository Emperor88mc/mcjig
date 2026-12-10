---
title: "feat: mcjig doctor --json for CI"
labels: ["good first issue", "enhancement"]
difficulty: easy
estimate: "1-2 hours"
---

## Goal

`mcjig doctor --json` emits a machine-readable report so CI can gate on it: fail the job
before downloading 52 MB because the JDK is too old.

## Where to work

- `src/mcjig/cli.py` — `cmd_doctor`
- `tests/test_cli.py` — new file
- `docs/quickstart.md` — one line under troubleshooting

## Shape

```json
{
  "ok": false,
  "checks": [
    {"name": "python", "status": "ok", "detail": "3.13"},
    {"name": "java", "status": "ok", "detail": "22", "path": "C:\\...\\java.exe"},
    {"name": "provider:paper", "status": "ok", "detail": "71 versions reachable"},
    {"name": "java for version", "status": "fail",
     "detail": "1.21.11 needs Java 21+, you have 22", "required": 21, "actual": 22}
  ]
}
```

## Notes

- Exit code must stay `0`/`1` so existing usage does not break.
- `_print` currently writes text directly. Refactor it to build a list of result objects
  and render either text or JSON from that — it is a small, clean change and makes the
  checks testable without capturing stdout.
- Keys should be stable; this is a CI contract. Document them.

## Acceptance criteria

- [ ] `mcjig doctor --json | jq .ok` works, and `jq` is not required
- [ ] Exit code is 1 when `ok` is false
- [ ] Text output is byte-identical to today's for the same machine
- [ ] Tests cover both renderers from the same check list

## How to verify

```bash
mcjig doctor --json
mcjig doctor --json --version 1.21.11 | python -c "import json,sys; print(json.load(sys.stdin)['ok'])"
```
