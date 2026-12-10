#!/usr/bin/env python3
"""Pull the numbers that decide whether this project is working.

Run monthly:

    python scripts/metrics.py

Every figure comes from a public API, so it can be re-derived and checked by
anyone — which is the only reason to trust a metrics file at all.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime

OWNER = "emperor88mc"
REPO = "mcjig"
PACKAGE = "mcjig"

UA = {"User-Agent": f"{REPO}-metrics/1.0"}


def get(url: str):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return {"__error__": f"HTTP {exc.code}"}
    except (urllib.error.URLError, OSError) as exc:
        return {"__error__": str(exc)}


def github() -> dict[str, str]:
    repo = get(f"https://api.github.com/repos/{OWNER}/{REPO}")
    out: dict[str, str] = {}
    if "__error__" in repo:
        return {"github": repo["__error__"]}
    out["stars"] = str(repo.get("stargazers_count", "?"))
    out["forks"] = str(repo.get("forks_count", "?"))
    out["open issues"] = str(repo.get("open_issues_count", "?"))
    out["watchers"] = str(repo.get("subscribers_count", "?"))
    return out


def contributors() -> dict[str, str]:
    """Unique contributors with merged PRs — the metric that actually matters.

    The API paginates at 100; enough to distinguish 5 from 25.
    """
    data = get(f"https://api.github.com/repos/{OWNER}/{REPO}/contributors?per_page=100")
    if isinstance(data, dict):
        return {"contributors": data.get("__error__", "?")}
    external = [c for c in data if c.get("login") != OWNER]
    return {
        "contributors (all)": str(len(data)),
        "contributors (external)": str(len(external)),
    }


def downloads() -> dict[str, str]:
    data = get(f"https://pypistats.org/api/packages/{PACKAGE}/recent")
    if "__error__" in data or "data" not in data:
        return {"pypi downloads (30d)": "unavailable (package not published yet?)"}
    d = data["data"]
    return {
        "pypi downloads (day)": f"{d.get('last_day', 0):,}",
        "pypi downloads (7d)": f"{d.get('last_week', 0):,}",
        "pypi downloads (30d)": f"{d.get('last_month', 0):,}",
    }


def dependents() -> dict[str, str]:
    data = get(
        "https://api.github.com/search/code"
        f"?q=mcjig+in:file+filename:pyproject.toml+filename:requirements.txt"
    )
    if "__error__" in data:
        return {"dependents (search)": "needs auth; check manually"}
    return {"dependents (search)": str(data.get("total_count", "?"))}


def open_prs() -> dict[str, str]:
    data = get(f"https://api.github.com/search/issues?q=repo:{OWNER}/{REPO}+is:pr+is:merged")
    if "__error__" in data:
        return {"merged PRs": "?"}
    return {"merged PRs": str(data.get("total_count", "?"))}


def main() -> int:
    rows: dict[str, str] = {}
    for fn in (github, contributors, downloads, dependents, open_prs):
        rows.update(fn())

    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    width = max(len(k) for k in rows)
    print(f"{REPO} metrics — {stamp}")
    print("=" * (width + 12))
    for key, value in rows.items():
        print(f"{key:<{width}}  {value}")

    print()
    print("Targets for the OSS program (community builders path):")
    print("  contributors (external) >= 20 in 12 months")
    print("  pypi downloads (30d)    -> sustained, 200k/mo is the maintainer bar")
    return 0


if __name__ == "__main__":
    sys.exit(main())
