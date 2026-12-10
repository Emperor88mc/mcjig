---
title: "ci: add a Windows job that boots a real server"
labels: ["good first issue", "ci"]
difficulty: easy-medium
estimate: "2 hours"
---

## Goal

The unit suite runs on Windows, but the process layer (subprocess spawn, stdout pumping,
`CREATE_NO_WINDOW`, teardown) is not proven against a real Minecraft server there. The
CHANGELOG lists this as a known limitation; close it.

## Where to work

- `.github/workflows/ci.yml` — extend the `e2e` job to a matrix including
  `windows-latest`
- `src/mcjig/server.py` — fix anything the run exposes
- `CHANGELOG.md` — remove the "no Windows-specific CI job" limitation

## Notes

- Java setup works on Windows via `actions/setup-java@v4` with temurin.
- The `~/.cache/mcjig` path differs: use `%LOCALAPPDATA%\mcjig`. `actions/cache` needs
  a Windows-appropriate path, which is the first thing that will bite.
- Watch for: line endings in `server.properties` (Java is fine with `\r\n` but the
  parser in the test fixture is not), and the `CREATE_NO_WINDOW` flag behaviour.
- Boot on a Windows runner is noticeably slower; raise `--ready-timeout` in the job
  rather than in the defaults.

## Acceptance criteria

- [ ] `e2e` job passes on `windows-latest`
- [ ] Cache step actually hits on the second run (check the job log)
- [ ] No zombie `java.exe` after the job — add a step asserting none remain
- [ ] `CHANGELOG.md` limitation removed

## How to verify

Push to a branch and let CI run; paste the job URL in the PR. Locally:

```powershell
mcjig run --accept-eula -- powershell -c "echo $env:MCJIG_RCON_PORT"
Get-Process java -ErrorAction SilentlyContinue   # should print nothing
```
