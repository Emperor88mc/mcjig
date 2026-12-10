<!--
  Thanks for the PR. The checklist below is short because these are the things
  that actually break in review, not ceremony. Tick what applies and delete
  what does not.
-->

## What this changes

<!-- One paragraph. Link the issue: Closes #123 -->

## Why

<!--
  The reasoning, not the diff. If you made a judgement call, say what the
  alternative was and why you rejected it — that is the part a reviewer cannot
  reconstruct from the code.
-->

## How it was verified

<!--
  Commands you ran and what they printed. If this touches provisioning, booting,
  or RCON, paste a real run — not "tests pass".
-->

```console
$ pytest -q
$ mcjig run --accept-eula -- echo ok
```

## Type

- [ ] Bug fix (has a test that fails without this change)
- [ ] New provider adapter
- [ ] New feature
- [ ] Documentation
- [ ] Refactor with no behaviour change (existing tests unchanged and green)
- [ ] CI / tooling

## Checklist

- [ ] `pytest -q` is green on my machine
- [ ] `ruff check src tests` and `ruff format --check src tests` pass
- [ ] New behaviour is covered by a test
- [ ] Provider tests use committed fixtures — **no network in tests**
- [ ] Docs updated if user-visible behaviour changed (`README.md`, `docs/`)
- [ ] `CHANGELOG.md` updated under `[Unreleased]` for anything a user would notice
- [ ] Commits are signed off (`git commit -s`) per the DCO
- [ ] Commit messages follow Conventional Commits

<!--
  Adapters only:
- [ ] `resolve(None)` cannot return an ALPHA build
- [ ] `resolve("x")` on an ALPHA-only version raises `ChannelNotAllowed`
- [ ] Every Artifact carries a digest, or this PR explains why not
- [ ] `mcjig run --provider <id> --accept-eula -- echo ok` output pasted above
- [ ] Row added to the provider table in `README.md`
-->

## Anything reviewers should know

<!--
  Tradeoffs, follow-ups, things you are unsure about. "I am not confident about
  the Windows path handling here" is genuinely useful — say it.
-->
