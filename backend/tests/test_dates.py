"""dates.parse on raw values copied from live source responses (2026-10-21)."""
import pytest

from dataijob.core import dates

REAL = [
    ("ashby", "2026-03-12T16:38:15.322+00:00", "2026-03-12T16:38:15+00:00"),
    ("greenhouse", "2026-09-16T09:11:57-04:00", "2026-09-16T13:11:57+00:00"),
    ("lever ms", 1786469891368, "2026-08-11T17:38:11"),  # time.gmtime(1786469891.368)
    ("workable", "2026-10-09", "2026-10-09T00:00:00+00:00"),
    ("recruitee", "2026-10-08 06:39:35 UTC", "2026-10-08T06:39:35+00:00"),
    ("personio", "2026-03-23T15:24:29+00:00", "2026-03-23T15:24:29+00:00"),
    ("remotive naive", "2026-10-17T16:04:29", "2026-10-17T16:04:29+00:00"),
    ("himalayas s", 1792600567, "2026-10-21T"),
    ("4dayweek s", 1792431347, "2026-10-19T"),
    ("arbeitnow s str", "1792605318", "2026-10-21T"),
    ("rss", "Tue, 20 Oct 2026 08:00:05 +0000", "2026-10-20T08:00:05+00:00"),
]


@pytest.mark.parametrize("name,raw,expected", REAL)
def test_real_formats(name, raw, expected):
    assert dates.parse(raw).startswith(expected), (name, dates.parse(raw))


@pytest.mark.parametrize("raw", [None, "", "not a date", 0, "1999-12-31", "2099-01-01", 1786469891368 * 1000])
def test_rejects_garbage_and_implausible(raw):
    assert dates.parse(raw) is None
