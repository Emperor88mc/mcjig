#!/usr/bin/env python3
"""File the seeded issues in docs/issues/ onto the GitHub tracker.

    python scripts/file_issues.py --dry-run
    python scripts/file_issues.py                 # uses GITHUB_TOKEN if set, else gh

Two backends, because requiring the `gh` CLI excludes people who do not have it:

  * REST API  — used when GITHUB_TOKEN is set. Fine-grained tokens need
                Issues: read+write. Classic tokens need `repo`.
  * gh CLI    — used when `gh` is on PATH and authenticated.

Idempotent by title: an issue whose title already exists is skipped, so a
partial failure can be re-run safely.

Every issue file is also readable and pasteable by hand; this script is a
convenience, not a requirement.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUES = ROOT / "docs" / "issues"

OWNER = "emperor88mc"
REPO = "mcjig"
API = f"https://api.github.com/repos/{OWNER}/{REPO}"

HEADER = re.compile(r"^---\n(?P<fm>.*?)\n---\n(?P<body>.*)$", re.DOTALL)

# Labels the issue files reference. Created if missing.
LABELS: dict[str, tuple[str, str]] = {
    "adapter": ("1D76DB", "New server-flavour provider"),
    "ci": ("BFD4F2", "Continuous integration"),
    "performance": ("FBCA04", "Speed and resource use"),
    "needs-triage": ("D4C5F9", "Not yet assessed by a maintainer"),
}


@dataclass
class Issue:
    path: Path
    title: str
    labels: list[str] = field(default_factory=list)
    body: str = ""


def parse(path: Path) -> Issue:
    text = path.read_text(encoding="utf-8")
    match = HEADER.match(text)
    if not match:
        raise ValueError(f"{path.name}: missing --- front matter ---")

    meta: dict[str, str] = {}
    for line in match.group("fm").splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()

    labels = re.findall(r'"([^"]+)"', meta.get("labels", ""))
    # Front matter is YAML-ish; strip quotes a YAML parser would drop.
    title = meta.get("title", path.stem).strip().strip('"').strip("'")
    difficulty = meta.get("difficulty", "")
    estimate = meta.get("estimate", "")

    body = match.group("body").strip()
    footer = []
    if difficulty or estimate:
        footer.append("---")
        footer.append(f"**Difficulty:** {difficulty or 'unspecified'}")
        footer.append(f"**Estimate:** {estimate or 'unspecified'}")
    if footer:
        body = body + "\n\n" + "\n".join(footer) + "\n"

    return Issue(path=path, title=title, labels=labels, body=body)


# -- REST backend ----------------------------------------------------------


class Api:
    def __init__(self, token: str) -> None:
        self.token = token

    def _request(self, url: str, *, method: str = "GET", payload: dict | None = None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Authorization": f"token {self.token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "mcjig-file-issues",
                **({"Content-Type": "application/json"} if data else {}),
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode()
            return json.loads(body) if body.strip() else {}

    def existing_titles(self) -> set[str]:
        titles: set[str] = set()
        for page in range(1, 6):
            rows = self._request(f"{API}/issues?state=all&per_page=100&page={page}")
            if not isinstance(rows, list) or not rows:
                break
            titles |= {row["title"] for row in rows if "pull_request" not in row}
            if len(rows) < 100:
                break
        return titles

    def ensure_labels(self) -> None:
        for name, (color, description) in LABELS.items():
            try:
                self._request(
                    f"{API}/labels",
                    method="POST",
                    payload={"name": name, "color": color, "description": description},
                )
                print(f"  label created : {name}")
            except urllib.error.HTTPError as exc:
                if exc.code == 422:
                    print(f"  label exists  : {name}")
                else:
                    print(f"  label failed  : {name} ({exc.code})")

    def create(self, issue: Issue) -> bool:
        try:
            row = self._request(
                f"{API}/issues",
                method="POST",
                payload={
                    "title": issue.title,
                    "body": issue.body,
                    "labels": issue.labels,
                },
            )
            print(f"  created: {row.get('html_url', '(no url)')}")
            return True
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode()[:200]
            print(f"  FAILED {issue.path.name}: {exc.code} {detail}", file=sys.stderr)
            return False


# -- gh backend ------------------------------------------------------------


class Gh:
    def existing_titles(self) -> set[str]:
        proc = subprocess.run(
            ["gh", "issue", "list", "--state", "all", "--limit", "200", "--json", "title"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(f"warning: could not list issues: {proc.stderr.strip()}", file=sys.stderr)
            return set()
        return {row["title"] for row in json.loads(proc.stdout or "[]")}

    def ensure_labels(self) -> None:
        for name, (color, description) in LABELS.items():
            subprocess.run(
                ["gh", "label", "create", name, "--color", color, "--description", description],
                capture_output=True,
                text=True,
            )

    def create(self, issue: Issue) -> bool:
        cmd = ["gh", "issue", "create", "--title", issue.title, "--body", issue.body]
        for label in issue.labels:
            cmd += ["--label", label]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"  FAILED {issue.path.name}: {proc.stderr.strip()}", file=sys.stderr)
            return False
        print(f"  created: {proc.stdout.strip()}")
        return True


def pick_backend():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return Api(token), "REST API"
    if shutil.which("gh"):
        return Gh(), "gh CLI"
    return None, "none"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    files = sorted(p for p in ISSUES.glob("*.md") if p.name != "INDEX.md")
    if not files:
        print("no issue files found", file=sys.stderr)
        return 1

    issues = [parse(p) for p in files]
    print(f"parsed {len(issues)} issue(s)")

    if args.dry_run:
        for issue in issues:
            print(f"\n--- {issue.path.name}")
            print(f"    title : {issue.title}")
            print(f"    labels: {', '.join(issue.labels) or '(none)'}")
            print(f"    body  : {len(issue.body.splitlines())} lines")
        print("\ndry run: nothing created")
        return 0

    backend, name = pick_backend()
    if backend is None:
        print(
            "no backend available.\n"
            "  Set GITHUB_TOKEN=... to use the REST API, or install the gh CLI.\n"
            "  Or open the files in docs/issues/ and paste them by hand.",
            file=sys.stderr,
        )
        return 1
    print(f"backend: {name}")

    backend.ensure_labels()
    seen = backend.existing_titles()
    print(f"existing issues: {len(seen)}")

    created = skipped = failed = 0
    for issue in issues:
        if issue.title in seen:
            print(f"  skip (exists): {issue.title}")
            skipped += 1
            continue
        if backend.create(issue):
            created += 1
        else:
            failed += 1

    print(f"\ncreated {created}, skipped {skipped}, failed {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
