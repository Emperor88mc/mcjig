# OSS program dossier

Working document for the Claude for Open Source application. Re-measure with
`python scripts/metrics.py` before updating; never eyeball these numbers.

## Criterion → evidence → gap

| Criterion | Threshold | Current | Gap | Reachable? |
|---|---|---|---|---|
| Maintainers / library authors | 500+ dependent repos, **or** 100+ dependent packages, **or** 200k+ combined monthly downloads | 0 downloads (unpublished) | everything | **Stretch.** Not this cycle. |
| Core contributors | Listed committer on CPython, Rust, Node TSC, Apache PMC, CNCF, kernel, Django, Rails, or similar | none | a foundation appointment | **No.** Requires years of standing, not a repo. |
| Active contributors | 100+ PRs merged into repos you don't own, last 12 months | 0 | 100 | **Possible but slow.** ~2/week for a year. |
| Community builders | One repo with 20+ unique external contributors with merged PRs, last 12 months | 0 | 20 | **Primary target.** |
| Critical infrastructure | Any maintained repo, OpenSSF criticality ≥ 0.4 | 0.0 | 0.4 | **No.** Needs inbound dependents and history. |

## Why community builders is the chosen path

With zero public repos and zero external contributions at the start, the three
history-dependent criteria (dependent repos, dependent packages, criticality) are
mathematically unreachable inside a year: they measure accumulated inbound demand, which
cannot be created by effort alone.

Unique external contributors is the one criterion that is *earned by design* rather than
by accumulation. It is also the one this project is architecturally built for — the
provider adapter is a small, independent, fully-specified unit of work whose count grows
every time Minecraft ships a version or a new server flavour appears.

## The "apply anyway" statement

Draft, for the catch-all path. Specific, no adjectives:

> mcjig runs real Minecraft servers inside CI. Minecraft has no headless test harness,
> so the entire plugin and mod ecosystem verifies behaviour against mocks that cannot see
> NMS, packets, or world persistence — and MockBukkit's unimplemented methods skip tests
> silently, so green runs regularly ship broken plugins. mcjig provisions a digest-verified
> server, waits on the server's own readiness line instead of sleeping, drives it over
> RCON, and tears it down in a `finally`. It is dependency-free, needs no Docker, and is
> usable from any language. The 764-star incumbent in this space mocks the API; nothing
> in the ecosystem runs the real thing portably from CI.

## Honest assessment

**Do not apply this cycle.** At v0.1.0 the project has one contributor, no dependents,
and no downloads. An application now would be rejected and would burn the "tell us about
it" goodwill that the catch-all clause is offering.

**Realistic application window: 9–12 months**, contingent on hitting the 20-contributor
bar in `docs/roadmap-90d.md`. The signal to apply is not a date — it is three consecutive
months of external contributors merging work without prompting.

**The trap to avoid:** manufacturing the metric. Stars can be bought and contributors can
be faked, and both would be visible in the graph, in the contributor list, and in the
commit authorship. The criterion is a proxy for "is this person a real maintainer" — the
only way to satisfy it durably is to actually become one.

## Evidence to collect as you go

Keep this current; reconstructing a year of history at application time is miserable.

- [ ] Screenshot of the contributor graph, dated, monthly
- [ ] List of external contributors with their merged PR links
- [ ] Named downstream projects using mcjig in CI
- [ ] PyPI download figures, monthly
- [ ] OpenSSF Scorecard score, monthly
- [ ] Any external write-up, talk, or mention — with URL and date
