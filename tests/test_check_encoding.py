"""Tests for scripts/check_encoding.py.

The checker is not importable as a package, so it is loaded from its path. These
tests exist because the failure it guards against is invisible: a file can be
mis-decoded, pass every other check, and only look wrong when a human reads it.
A guard that quietly stops guarding is worse than no guard.
"""

from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "check_encoding.py"


@pytest.fixture(scope="module")
def checker():
    spec = importlib.util.spec_from_file_location("check_encoding", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def damage(text: str) -> str:
    """Reproduce what PowerShell's Get-Content/Set-Content round trip does."""
    out = []
    for byte in text.encode("utf-8"):
        try:
            out.append(bytes([byte]).decode("cp1252"))
        except UnicodeDecodeError:
            out.append(bytes([byte]).decode("latin-1"))
    return "".join(out)


@pytest.mark.parametrize(
    "text",
    [
        "em dash \u2014 here",
        "en dash \u2013 here",
        "curly \u201cquotes\u201d here",
        "apostrophe it\u2019s",
        "ellipsis wait\u2026",
        "accented na\u00efve caf\u00e9",
        "box drawing \u2500\u2502",
        "cjk \u4f60\u597d",
        "emoji \U0001f600",
    ],
)
def test_detects_and_repairs_every_character_class(checker, text):
    damaged = damage(text)
    assert damaged != text

    # The damage is mid-string, not at index 0: find where it actually starts.
    lead = next(i for i, char in enumerate(damaged) if ord(char) > 0x7F)
    width = checker.mojibake_at(damaged, lead)
    assert width > 0, f"no damage detected in {ascii(damaged)}"

    repaired, count = checker.repair(damaged)
    assert repaired == text
    assert count >= 1


def test_plain_ascii_is_never_reported(checker):
    text = "ordinary ascii text with no surprises"
    assert checker.repair(text) == (text, 0)
    for i in range(len(text)):
        assert checker.mojibake_at(text, i) == 0


def test_genuine_unicode_is_left_alone(checker):
    """A real em dash must not be mistaken for damage -- there is no lead byte."""
    text = "an em dash \u2014 and a quote \u201d"
    assert checker.repair(text) == (text, 0)


def test_repair_preserves_surrounding_text(checker):
    text = "before \u2014 middle \u201cquoted\u201d after"
    damaged = damage(text)
    repaired, count = checker.repair(damaged)
    assert repaired == text
    assert count == 3  # em dash, open quote, close quote


def test_cli_reports_clean_tree():
    result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "encoding clean" in result.stdout


def test_cli_exits_nonzero_on_damage(tmp_path):
    """Exercised through the CLI, because that is what CI actually runs."""
    import shutil

    repo = tmp_path / "repo"
    repo.mkdir()
    shutil.copy(SCRIPT, repo / "check_encoding.py")
    (repo / "bad.md").write_text(damage("dash \u2014"), encoding="utf-8")

    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "bad.md"], cwd=repo, check=True)

    result = subprocess.run(
        [sys.executable, str(repo / "check_encoding.py")],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "DAMAGED" in result.stderr


def test_flags_an_ascii_flattened_dash(checker, tmp_path):
    """Encoding text as ASCII turns an em dash into '?', which is not mojibake.

    The checks above cannot see it, and it reads like a typo rather than damage,
    so it needs its own detector.
    """
    doc = tmp_path / "notes.md"
    text = "already have ? a fork\n"
    assert checker.flattened_dashes(doc, text) == [1]
    clean = "already have an ordinary dash-free sentence\n"
    assert checker.flattened_dashes(doc, clean) == []
    # Only prose: a question mark in source code is not suspicious.
    code = tmp_path / "x.py"
    assert checker.flattened_dashes(code, "x = cond ? 1 : 2\n") == []
