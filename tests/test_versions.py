from __future__ import annotations

import pytest

from mcjig.versions import Version, newest, sort_versions


def test_parses_both_numbering_schemes() -> None:
    assert Version.parse("1.21.11").parts == (1, 21, 11)
    assert Version.parse("26.4").parts == (26, 4)


def test_orders_across_the_rename() -> None:
    # The whole reason this module exists: string sorting puts "26.4" first.
    assert Version.parse("1.21.11") < Version.parse("26.4")
    assert max([Version.parse("1.21.11"), Version.parse("26.4")]).raw == "26.4"


def test_prerelease_sorts_before_its_release() -> None:
    rc = Version.parse("26.4-rc-2")
    assert rc.is_prerelease
    assert rc < Version.parse("26.4")


def test_sort_versions_is_oldest_first() -> None:
    assert sort_versions(["26.4", "1.21.11", "26.3", "1.20.1"]) == [
        "1.20.1",
        "1.21.11",
        "26.3",
        "26.4",
    ]


def test_newest_ignores_prereleases_by_default() -> None:
    assert newest(["1.21.11", "26.4-rc-1"]) == "1.21.11"
    assert newest(["1.21.11", "26.4-rc-1"], include_prerelease=True) == "26.4-rc-1"


def test_snapshots_are_recognised_as_prereleases() -> None:
    assert Version.parse("26.4.1-snapshot-3").is_prerelease


@pytest.mark.parametrize("bad", ["", "latest", "1.21.x", "v26.4"])
def test_rejects_nonsense(bad: str) -> None:
    with pytest.raises(ValueError):
        Version.parse(bad)
