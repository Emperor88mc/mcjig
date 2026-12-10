# 90-day plan

Numbers, not vibes. Each phase has a target tied to a measurable outcome, and the
metric script (`scripts/metrics.py`) is the source of truth — run it monthly and paste
the table into the tracking issue.

Baseline at v0.1.0: 1 contributor, 0 downloads, 0 dependents. Everything below is
additive to that.

---

## Weeks 1–2 — make it real and findable

**Do:**
- Publish v0.1.0 to PyPI. A release that only exists on GitHub is invisible to the
  population that would actually use it.
- Open the 12 seeded issues (see `docs/issues/`), labelled, with acceptance criteria.
- Pin a "Start here" issue that links the good-first-issues and the adapter guide.
- Enable Discussions.
- Post the launch drafts in `docs/launch/`. Lead with the problem, never the project.

**Targets:**
| Metric | Target |
|---|---|
| Issues open with a named next step | 12 |
| External issues triaged within 24h | 100% |
| First external issue opened | ≥ 1 |

**The only failure mode that matters here:** going quiet after launch. If nobody files
anything in two weeks, the diagnosis is that the README did not communicate the problem
— not that the problem does not exist.

---

## Weeks 3–6 — first external contributors

**Do:**
- Review every PR within 48 hours. Review latency, not code quality, is what kills
  small projects — a good PR sitting for nine days is a contributor lost forever.
- Merge at least one adapter PR.
- Open 2 PRs per week into adjacent projects: MockBukkit, packwiz, PrismarineJS,
  Minestom, Modrinth tooling. This builds the *active contributor* record and, more
  importantly, the relationships that make people trust your repo.

**Targets:**
| Metric | Target |
|---|---|
| Unique external contributors | 5 |
| Median time to first review | < 48h |
| External PRs merged | 3 |
| PRs merged into projects you don't own | 12 |

---

## Weeks 7–12 — find out if anyone depends on it

**Do:**
- Ship v0.2 with a demonstrated breaking-change policy (a deprecation, a migration
  note, and a major-ish version bump done properly).
- Get mcjig into one other project's CI. One real dependent is worth 50 stars.
- Write one post that is genuinely useful and not about mcjig — e.g. "why your plugin
  tests pass while your plugin is broken", using MockBukkit's silent-skip behaviour as
  the hook.

**Targets:**
| Metric | Target |
|---|---|
| Unique external contributors | 12 |
| Known downstream dependents | 1 |
| 30-day PyPI downloads | 500 |
| Open issues older than 30 days | 0 |

---

## Weeks 13+ — compounding

**Targets (the OSS-program bar):**
| Metric | Target | Program criterion |
|---|---|---|
| Unique external contributors, 12 months | **20** | Community builders |
| Combined monthly downloads | 200,000 | Maintainers / library authors |
| OpenSSF Scorecard | ≥ 8.0 | posture, not a criterion |
| PRs merged into repos you don't own, 12 months | 100 | Active contributors (stretch) |

**Honest read:** the 20-contributor bar is reachable if the adapter matrix keeps
producing independent, small, verifiable tasks — every Minecraft release and every new
server flavour mints fresh work. The 200k downloads bar is a stretch and depends on
getting into a few high-traffic CI templates. The 100-merged-PRs bar requires a
deliberate parallel habit of contributing outward, which is worth doing anyway.

---

## The recurring loop, every Minecraft release

This is the engine. Put it in the release checklist:

1. `mcjig versions` — which versions are new?
2. `mcjig doctor --version <new>` — does the newest build resolve?
3. Run the e2e job against it.
4. Open adapters/verification issues for anything that broke.
5. Cut a release noting the new version as supported.

Each cycle produces a handful of small, well-specified, externally-completable tasks.
That is the whole strategy: not persuading people to contribute, but arranging for
there to be something contributable.
