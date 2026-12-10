# Contributing to mcjig

Thanks for considering it. This document is short on purpose: what to work on, how to
get a change merged quickly, and how to end up with commit rights if you want them.

## Quick start

```bash
git clone https://github.com/emperor88mc/mcjig
cd mcjig
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q
```

You should get a green suite in well under a minute. The tests do not need the network
and do not download a server — provider responses are committed as fixtures.

Run the CLI against real APIs any time:

```bash
mcjig doctor
mcjig versions --provider paper --limit 5
mcjig resolve --version 1.21.11
```

## What to work on

| You want to… | Do this |
|---|---|
| Start small | [`good first issue`](https://github.com/emperor88mc/mcjig/labels/good%20first%20issue) |
| Add a server flavour | [`adapter`](https://github.com/emperor88mc/mcjig/labels/adapter) — see [docs/adapter-authoring.md](docs/adapter-authoring.md) |
| Improve docs | Any doc issue; docs PRs are reviewed fastest |
| Fix a bug | Reproduce it in a test first, then fix it |

If you are unsure whether an idea fits, open an issue and ask before writing code. That
saves you a day.

## Ground rules

- **Tests first for bug fixes.** A PR that fixes a bug without a test that fails before
  it will be asked for one.
- **No network in tests.** Monkeypatch `providers.get_json` and commit a fixture.
- **Keep diffs reviewable.** One concern per PR. A 900-line PR that also reformats a
  file cannot be reviewed properly and will sit.
- **Explain the why in the commit message.** Link the issue. `fix: handle alpha-only
  versions (#42)` beats `fix bug`.
- **Be decent.** See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## The contributor ladder

Being explicit about this is the point — you should never have to guess where you stand
or what the next step is.

### 1. Contributor
Merge one pull request.

You get: your name in the release notes, and the right to be pinged on issues you filed.

### 2. Regular contributor
**5 merged PRs**, at least 3 of them non-trivial (a real behaviour change, an adapter, or
a test that catches a real bug).

You get: `triage` permission — you can label, close duplicates, and ask for reproductions
without waiting for a maintainer.

### 3. Reviewer
**10 merged PRs** and a track record of reviews that are specific and kind on other
people's PRs.

You get: write access to review, and a review counts toward merging once a maintainer
approves. This is the biggest jump in trust, and it is the level that actually scales the
project.

### 4. Maintainer
**Sustained involvement over ~3 months**: reviewing regularly, and having landed at least
one adapter or one design-level change.

You get: merge rights on `main`, the ability to cut releases, and a say in roadmap calls.
Added to `CODEOWNERS`.

### Removing access
Inactive for 6 months without a note → moved to emeritus, access revoked. Coming back is
fine and easy. This is housekeeping, not a judgement.

## Review expectations

- A first response within **48 hours**, usually much faster. If a PR goes quiet for a
  week, ping it — that is a maintainer failure, not yours.
- Reviews will say *why*, not just *what*. If a review is unclear, ask; that is useful
  feedback about the review.
- Style is enforced by `ruff` and CI, so reviews are about design and correctness.

## Commit and PR conventions

- [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`,
  `docs:`, `test:`, `refactor:`, `chore:`.
- Sign off your commits (`git commit -s`) — this project uses the
  [DCO](https://developercertificate.org/) rather than a CLA, so there is nothing to
  sign and no paperwork.
- Fill in the PR template. The checklist exists because those are the things that
  actually break.

## Adding a provider

The most useful thing most people can do. Read
[docs/adapter-authoring.md](docs/adapter-authoring.md) — it walks through a real adapter
end to end, including the awkward case where an upstream publishes no checksum.

## Releasing (maintainers)

```bash
# 1. bump version in pyproject.toml and src/mcjig/__init__.py
# 2. update CHANGELOG.md
git tag -a v0.1.1 -m "v0.1.1"
git push --tags
# 3. the release workflow builds and publishes to PyPI via trusted publishing
```

## Licence

Contributions are accepted under Apache-2.0. By submitting a PR you agree to license
your contribution under those terms, certified by your DCO sign-off.
