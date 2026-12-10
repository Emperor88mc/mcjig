---
title: "adapter: Fabric provider"
labels: ["adapter", "good first issue", "help wanted"]
difficulty: medium
estimate: "3-5 hours"
---

## Goal

Support Fabric servers: `mcjig run --provider fabric --version 1.21.11`.

## Why it matters

Fabric is the most-used modding platform, and its endpoint publishes **no server-jar
checksum** — so it is also the adapter that forces a real design decision about
unverified artifacts. Solving it here unblocks NeoForge and anything similar.

## Where to work

- `src/mcjig/providers.py` — add `FabricProvider`, register in `PROVIDERS`
- `tests/test_providers.py` — add fixture-driven tests
- `tests/fixtures/fabric_*.json` — captured real responses
- `docs/adapter-authoring.md` — the walkthrough uses Fabric as its example; update it
  with what you actually found
- `README.md` — provider table row

## Approach

```python
BASE = "https://meta.fabricmc.net/v2"

def list_versions(self):
    return [v["version"] for v in get_json(f"{self.BASE}/versions/game") if v.get("stable")]

def resolve(self, version=None, *, allow_alpha=False):
    version = version or self.list_versions()[0]
    loaders = get_json(f"{self.BASE}/versions/loader/{version}")
    ...
```

The server jar comes from
`{BASE}/versions/loader/{version}/{loader}/{installer}/server/jar`.

## The hard part

That endpoint publishes no digest, and `Cache.fetch` refuses unverified artifacts by
design. Pick one and justify it in the PR:

1. Pin digests per release in a checked-in `fabric.json`; fail for versions not pinned.
2. Add `Artifact.unverified_reason` and require explicit `--allow-unverified`, with a
   printed warning.

Either is defensible. Silently skipping verification is not.

## Acceptance criteria

- [ ] `mcjig versions --provider fabric` lists versions newest-first
- [ ] `mcjig resolve --provider fabric --version 1.21.11` returns a `Build`
- [ ] `resolve(None)` never returns an ALPHA build
- [ ] Tests pass offline using committed fixtures (no network)
- [ ] A real boot is demonstrated, or the PR is a draft saying what blocked it

## How to verify

```bash
pytest -q
mcjig doctor --provider fabric --version 1.21.11
mcjig run --provider fabric --version 1.21.11 --accept-eula -- echo ok
```

Paste the real output in the PR. If it does not boot, say so — a draft PR is welcome.
