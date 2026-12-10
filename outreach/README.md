# Reach: the six moves, itemised

Status as of 2026-12-10. Everything here is either done, or blocked on one action only you can take
(your GitHub/PyPI/Stack Overflow login). Nothing is waiting on a decision.

| # | Move | State | What is left |
| --- | --- | --- | --- |
| 0 | PyPI | blocked on you | trusted-publisher setup; every link below funnels into `pip install mcjig`, which currently 404s |
| 1 | Plugin templates | drafted, ready to push | two patches in `template-prs.md`; needs your fork + push |
| 2 | The recurring question | drafted | `posts.md`, Stack Overflow answer ready to paste |
| 3 | Action Marketplace | ready, no code change | `action.yml` already has name/description/author/branding; tick the box on a release |
| 4 | Discord / SpigotMC | drafted | `posts.md`; post as a reply, not an announcement |
| 5 | Version drops | playbook + template | `README.md` below, reuse every release |
| 6 | One credible author | drafted | `posts.md`; two direct asks |

Item 0 is the only true blocker. Posting into any of these channels while `pip install mcjig` fails
converts attention into a dead end, which is worse than silence.

---

## 3. Action Marketplace — the exact steps

The Marketplace listing needs nothing new in the repo. `action.yml` at the repo root already has the
four required fields:

```yaml
name: mcjig
description: Provision, boot, and test a real Minecraft server in CI.
author: emperor88mc
branding: { icon: box, color: green }
```

To publish:

1. Cut a release: `git tag v1.0.0 && git push origin v1.0.0`. The release workflow already handles
   the build; a tag alone is enough to create the GitHub Release.
2. On the release page, tick **"Publish this Action to the GitHub Marketplace"**.
3. Accept the Marketplace Developer Agreement, pick the categories: *Testing* and *Continuous
   integration*.
4. The listing goes live immediately; `uses: emperor88mc/mcjig@v1` works either way, so nothing in
   the README changes.

Two things worth fixing before the listing goes live, because they are what a Marketplace visitor
sees first:

- The description is one line and has no search keywords. Change it to
  `Run integration tests against a real Paper or vanilla Minecraft server in CI. No Docker.`
  (People search "minecraft", "paper", "integration test", "ci" — all four are now in the string.)
- Add GitHub topics so the repo is findable outside the Marketplace:
  `minecraft`, `paper`, `spigot`, `bukkit`, `minecraft-server`, `integration-testing`, `ci`,
  `testcontainers`, `paper-plugin`, `testing`.

---

## 5. Version-drop playbook

Minecraft ships roughly twice a year, and every release breaks somebody's build. That is a scheduled
announcement you do not have to manufacture. On each release:

1. **Within 24h:** `mcjig resolve --version <new>` and post the result. If it works, that is the
   whole announcement: "mcjig resolves and boots <new> today." If it does not, say what broke —
   that post is worth more than a success.
2. **Release note** (template below), one per version.
3. **One `good first issue`**: "add fixture recordings for <new>" or "verify <provider> on <new>".
   The treadmill is the contributor engine; a version bump is the cheapest possible task.
4. **Update the demo**: bump `VERSION` in `examples/mockbukkit-blindspot/real_server_check.py` when
   the default moves, so the example never rots.

### Release note template

```
mcjig <version> — <minecraft version> on day one

- `mcjig resolve --version <mc>` → <provider> build <n> (<channel>)
- boot to ready: <x>s on a 2-core runner (from the server's own `Done (x.xs)!` line)
- <one line on what needed changing, or "no changes required">
- demo still reproduces: examples/mockbukkit-blindspot

pip install "mcjig @ git+https://github.com/emperor88mc/mcjig@v<version>"
```

The boot time is the number to keep publishing. It is the only claim in the README a reader can
falsify in one command, so it is the claim that earns trust.