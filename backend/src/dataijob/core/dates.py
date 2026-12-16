"""Normalise the posting dates job sources send into UTC ISO strings.

Formats seen in live responses on 2026-10-21:
  ISO with offset     Ashby publishedAt, Greenhouse first_published, Personio createdAt, remoteok date, jobicy, workingnomads
  ISO without offset  remotive publication_date (treated as UTC)
  date only           Workable published_on, Arbeitsagentur datumErsteVeroeffentlichung
  epoch seconds       himalayas pubDate, 4dayweek posted, arbeitnow created_at
  epoch milliseconds  Lever createdAt (read as seconds it lands tens of thousands of years ahead)
  "... UTC" text      Recruitee published_at
  RFC 822             RSS pubDate
Anything unparseable or implausible becomes None rather than a wrong date.
"""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

EARLIEST = datetime(2000, 1, 1, tzinfo=timezone.utc)


def parse(raw) -> str | None:
    if raw is None or raw == "":
        return None
    dt = None
    try:
        if isinstance(raw, (int, float)) or (isinstance(raw, str) and raw.strip().isdigit()):
            n = float(raw)
            dt = datetime.fromtimestamp(n / 1000 if n > 1e11 else n, tz=timezone.utc)  # > 1e11: milliseconds
        else:
            s = str(raw).strip()
            iso = s.replace(" UTC", "+00:00").replace("Z", "+00:00")
            try:
                dt = datetime.fromisoformat(iso)
            except ValueError:
                dt = parsedate_to_datetime(s)  # RFC 822 (RSS)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, OverflowError, OSError):
        return None
    dt = dt.astimezone(timezone.utc)
    if dt < EARLIEST or dt > datetime.now(timezone.utc) + timedelta(days=2):
        return None
    return dt.isoformat(timespec="seconds")
