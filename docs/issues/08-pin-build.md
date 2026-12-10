---
title: "feat: pin an exact Paper build number"
labels: ["enhancement", "good first issue"]
difficulty: easy
estimate: "1-2 hours"
---

## Goal

`mcjig run --provider paper --version 1.21.11 --build 132`

## Why it matters

Reproducibility. `resolve` picks the newest stable build, which means a suite that passed
yesterday can run against different server bytes today. For a testing tool that is a real
flaw — the CHANGELOG lists it as a known limitation.

## Where to work

- `src/mcjig/providers.py` — `Provider.resolve` signature, `PaperProvider`
- `src/mcjig/cli.py` — `--build` on `resolve`, `provision`, `run`
- `tests/test_providers.py`
- `docs/quickstart.md`

## Design question to settle first

`resolve(self, version, *, allow_alpha)` is the abstract signature. Adding `build` means
either:

- widening the ABC to `resolve(self, version, *, build=None, allow_alpha=False)` — every
  provider must accept it, and most can honour it (find that id in the list), or
- raising `ProviderError("build pinning not supported by <provider>")` where it cannot.

The second is fine and honest; a provider that cannot pin should say so rather than
silently ignore the argument. Make sure it is an explicit error, not a no-op.

## Acceptance criteria

- [ ] `--build 132` resolves exactly that build
- [ ] A nonexistent build id gives a clear error naming the builds that do exist nearby
- [ ] Omitting `--build` behaves exactly as today
- [ ] Providers that cannot pin raise a clear error rather than ignoring it
- [ ] Test covers pin-hit, pin-miss, and no-pin

## How to verify

```bash
mcjig resolve --version 1.21.11 --build 132
mcjig resolve --version 1.21.11 --build 99999   # expect a clear error
```
