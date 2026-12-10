---
title: "adapter: Purpur provider"
labels: ["adapter", "good first issue"]
difficulty: easy-medium
estimate: "2-3 hours"
---

## Goal

`mcjig run --provider purpur --version 1.21.11`

## Why it matters

Purpur is a widely used Paper fork. It follows Paper's API shape closely, so this is the
easiest adapter to write and the best second example of the pattern — a contributor can
finish it in an afternoon.

## Where to work

- `src/mcjig/providers.py` — `PurpurProvider`
- `tests/test_providers.py`, `tests/fixtures/purpur_*.json`
- `README.md` — provider table row

## Approach

- Versions: `https://api.purpurmc.org/v2/purpur`
- Builds: `https://api.purpurmc.org/v2/purpur/{version}`
- Download: `https://api.purpurmc.org/v2/purpur/{version}/{build}/download`
- Digest: the builds endpoint returns an `md5`. `Cache` supports sha256/sha1 today —
  either extend it with md5 (and say why md5 is acceptable here, i.e. integrity not
  authenticity) or find a sha256 source.

Everything else mirrors `PaperProvider`. Consider extracting a shared
`_resolve_from_channel_list` helper if the duplication starts to bite — but only then;
premature abstraction across two adapters is worse than the duplication.

## Acceptance criteria

- [ ] `mcjig versions --provider purpur` works
- [ ] `resolve` picks the newest stable build
- [ ] The artifact is digest-verified before use
- [ ] Offline tests with committed fixtures
- [ ] Real boot demonstrated

## How to verify

```bash
mcjig versions --provider purpur --limit 5
mcjig run --provider purpur --version 1.21.11 --accept-eula -- echo ok
```
