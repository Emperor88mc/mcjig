#!/usr/bin/env python3
"""File the seeded issues in docs/issues/ onto the GitHub tracker.

    python scripts/file_issues.py --dry-run
    python scripts/file_issues.py

Requires the `gh` CLI, authenticated. Idempotent by title: an issue whose title
already exists is skipped, so a partial failure can be re-run safely.

This is a convenience, not a requirement — every issue file is also readable and
pasteable by hand.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUES = ROOT / "docs" / "issues"

HEADER = re.compile(r"^---\n(?P<fm>.*?)\n---\n(?P<body>.*)$", re.DOTALL)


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
    # Front matter is YAML-ish; strip the quotes a YAML string would not keep.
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


def existing_titles() -> set[str]:
    proc = subprocess.run(
        ["gh", "issue", "list", "--state", "all", "--limit", "200", "--json", "title"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(f"warning: could not list existing issues: {proc.stderr.strip()}", file=sys.stderr)
        return set()
    return {row["title"] for row in json.loads(proc.stdout or "[]")}


def create(issue: Issue) -> bool:
    # Write the body without its front matter to a temp file: passing the source
    # file directly would publish the YAML header into the issue.
    with tempfile.NamedTemporaryFile(
        "w", suffix=".md", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(issue.body)
        body_path = handle.name
    try:
        cmd = ["gh", "issue", "create", "--title", issue.title, "--body-file", body_path]
        for label in issue.labels:
            cmd += ["--label", label]
        proc = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        Path(body_path).unlink(missing_ok=True)
    if proc.returncode != 0:
        print(f"  FAILED {issue.path.name}: {proc.stderr.strip()}", file=sys.stderr)
        return False
    print(f"  created: {proc.stdout.strip()}")
    return True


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

    seen = existing_titles()
    created = skipped = failed = 0
    for issue in issues:
        if issue.title in seen:
            print(f"  skip (exists): {issue.title}")
            skipped += 1
            continue
        if create(issue):
            created += 1
        else:
            failed += 1

    print(f"\ncreated {created}, skipped {skipped}, failed {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
