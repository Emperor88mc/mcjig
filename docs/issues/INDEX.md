# Seeded issues

Twelve issues written to be filed as-is. Each has exact file paths, acceptance criteria,
an honest time estimate, and a verification command — because "good first issue" on a
vague task is worse than no label at all.

These exist so that the first outsider who arrives has somewhere obvious to start.

## File them

`gh` is the natural tool:

```bash
gh label create adapter --color 1D76DB --description "New provider adapter" 2>/dev/null || true
gh label create "good first issue" --color 7057FF 2>/dev/null || true
gh label create "help wanted" --color 008672 2>/dev/null || true

python scripts/file_issues.py --dry-run   # see what would be created
python scripts/file_issues.py             # create them
```

Or paste each file's body into the GitHub web UI, using the `title` from its front
matter.

## The twelve

| # | Title | Label | Estimate |
|---|---|---|---|
| [01](01-fabric-provider.md) | adapter: Fabric provider | `adapter` `good first issue` | 3–5 h |
| [02](02-neoforge-provider.md) | adapter: NeoForge provider | `adapter` `help wanted` | 4–6 h |
| [03](03-purpur-provider.md) | adapter: Purpur provider | `adapter` `good first issue` | 2–3 h |
| [04](04-doctor-json.md) | feat: `mcjig doctor --json` for CI | `good first issue` | 1–2 h |
| [05](05-windows-e2e.md) | ci: Windows job that boots a real server | `good first issue` `ci` | 2 h |
| [06](06-provision-idempotent.md) | perf: `provision` writes on every run | `good first issue` | 1–2 h |
| [07](07-mod-directory.md) | feat: deploy mods, not just plugins | `help wanted` | 3–4 h |
| [08](08-pin-build.md) | feat: pin an exact Paper build | `good first issue` | 1–2 h |
| [09](09-adopt-root.md) | fix: refuse to take over a foreign directory | `good first issue` | 2 h |
| [10](10-plugin-diagnosis.md) | feat: diagnose why a plugin failed to load | `good first issue` | 2–3 h |
| [11](11-structured-logs.md) | feat: structured log capture | `help wanted` | 3 h |
| [12](12-port-race.md) | fix: `free_port()` is racy | `good first issue` | 2–3 h |

## Suggested order for a newcomer

`04` → `08` → `03` → `01`. Each is a bit harder than the last and each teaches one part
of the codebase: the CLI, the provider interface, a real adapter, then an adapter with a
genuine open question (Fabric publishes no checksum).

## The pinned "Start here" issue

After filing, create one more issue, pin it, and link all twelve:

> **New here? Start with one of these.**
>
> No prior knowledge of Minecraft internals needed. Every issue below names the exact
> files to touch and the command that proves it works.
>
> - [#4 doctor --json](…) — CLI, ~1 h
> - [#8 pin a build](…) — provider interface, ~2 h
> - [#3 Purpur adapter](…) — a complete new adapter, ~3 h
> - [#1 Fabric adapter](…) — one open design question, ~4 h
>
> Unsure? Comment on the issue and ask before writing code — that is cheaper for
> everyone than a PR that goes the wrong way.
