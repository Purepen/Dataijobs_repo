"""Company logos (PLAN 11.7): found on the company's own job board, else its website's touch icon; resized to a small
PNG and stored once in `company_logos`, so every later posting by that company reuses it. Served from our own host.

Where each board keeps the company's logo was checked on live boards (2026-12-18), not assumed:
  greenhouse      og:image / <img class=logo> under recruiting.cdn.greenhouse.io/external_greenhouse_job_boards/logos/
                  (databricks' og:image is a careers banner on its own site: rejected by the host/path rule)
  ashby           "logoSquareImageUrl" in the page data (app.ashbyhq.com/api/images/org-theme-logo/...); the page's
                  icons are Ashby's own, og:image is a social banner
  lever, lever_eu og:image under lever-client-logos
  smartrecruiters og:image under c.smartrecruiters.com/sr-company-logo-prod/ (custom career sites: none)
  workable        <link rel=icon> under /accounts/<id>/192x192/ (the static favicon is Workable's own: rejected)
  personio        <img class=logo> under assets.cdn.personio.de/logos/
  teamtailor      apple-touch-icon under teamtailor-cdn .../favicon_apple-v3/
  recruitee       none on the board (bunq's redirects to its own careers site) -> website icon or initials
Only company-specific asset paths are accepted, so a vendor's own logo or a banner is never stored as a company logo.
SVG is never stored (it can carry script). Images are re-encoded as PNG, at most 128 x 128 px.

Run: uv run python -m dataijob.discovery.logos [--limit N] [--max-minutes M] [--keep-awake]
"""
from __future__ import annotations

import argparse
import html as _html
import io
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse

from PIL import Image

from ..core import db
from .pacing import keep_awake
from .probe import BOARD_PAGES
from ..sources.http import session

MAX_SIDE = 128
MAX_DOWNLOAD = 2_000_000          # bytes; a logo larger than this is not a logo
REFRESH_DAYS = 30
MIN_GAP_S = {"workable": 4.0, "teamtailor": 0.5, "personio": 0.25, "recruitee": 0.5, "greenhouse": 1.0}   # same limits as discovery

RULES: dict[str, list[re.Pattern]] = {
    "greenhouse": [re.compile(r'"(https://[^"]*recruiting\.cdn\.greenhouse\.io/external_greenhouse_job_boards/logos/[^"]+)"')],
    "ashby": [re.compile(r'"logoSquareImageUrl"\s*:\s*"(https://app\.ashbyhq\.com/api/images/org-theme-logo/[^"]+)"'),
              re.compile(r'"logoWordmarkImageUrl"\s*:\s*"(https://app\.ashbyhq\.com/api/images/org-theme-wordmark/[^"]+)"')],
    "lever": [re.compile(r'"(https://lever-client-logos\.s3[^"]+)"')],
    "lever_eu": [re.compile(r'"(https://lever-client-logos[^"]+)"')],
    "smartrecruiters": [re.compile(r'"(https://c\.smartrecruiters\.com/sr-company-logo-prod/[^"]+)"')],
    "workable": [re.compile(r'"(https://[^"]+/accounts/[^"/]+/192x192/[^"]+)"')],
    "personio": [re.compile(r'"(https://assets\.cdn\.personio\.de/logos/[^"]+)"')],
    "teamtailor": [re.compile(r'"(https://images\.teamtailor-cdn\.com/[^"]*favicon_apple[^"]+)"')],
    "recruitee": [],
}
TOUCH_ICON = re.compile(r'<link[^>]+rel="apple-touch-icon(?:-precomposed)?"[^>]*>', re.I)

_locks: dict[str, threading.Lock] = {}
_last: dict[str, float] = {}


def _pace(ats: str) -> None:
    gap = MIN_GAP_S.get(ats)
    if not gap:
        return
    with _locks.setdefault(ats, threading.Lock()):
        wait = _last.get(ats, 0) + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[ats] = time.monotonic()


def board_logo_url(ats: str, page: str) -> str | None:
    for rx in RULES.get(ats, []):
        m = rx.search(page)
        if m:
            return _html.unescape(m.group(1)).replace("\\u0026", "&")
    return None


ATS_HOSTS = ("greenhouse.io", "ashbyhq.com", "lever.co", "workable.com", "smartrecruiters.com", "personio.de",
             "personio.com", "recruitee.com", "teamtailor.com")


def _is_ats_host(host: str) -> bool:
    return any(host == h or host.endswith("." + h) for h in ATS_HOSTS)


def site_icon_url(home_url: str, page: str) -> str | None:
    tag = TOUCH_ICON.search(page)
    href = re.search(r'href="([^"]+)"', tag.group(0)) if tag else None
    return urljoin(home_url, _html.unescape(href.group(1))) if href else None


def to_png(raw: bytes) -> tuple[bytes, int, int]:
    """Re-encode as PNG within MAX_SIDE x MAX_SIDE. Raises on anything Pillow cannot read (incl. SVG)."""
    im = Image.open(io.BytesIO(raw))
    im.load()
    if im.width < 16 or im.height < 16:
        raise ValueError(f"too small ({im.width}x{im.height})")
    ratio = im.width / im.height
    if not 0.4 <= ratio <= 3.5:                     # wordmarks reach ~3:1 (561x183 live); wider is a banner
        raise ValueError(f"not logo-shaped ({im.width}x{im.height})")
    im = im.convert("RGBA")
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue(), im.width, im.height


def _download(s, url: str) -> bytes:
    r = s.get(url, timeout=30, stream=True)
    r.raise_for_status()
    ctype = r.headers.get("content-type", "").lower()
    # Lever's S3 logos are served as application/octet-stream (live, 2026-12-18): judge by content, not by label.
    if "svg" in ctype or not (ctype.startswith("image/") or "octet-stream" in ctype):
        raise ValueError(f"not a raster image ({ctype or 'no content-type'})")
    data = r.raw.read(MAX_DOWNLOAD + 1, decode_content=True)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError("image too large")
    if data.lstrip()[:5].lower() in (b"<?xml", b"<svg ", b"<svg>", b"<!doc", b"<html"):
        raise ValueError("not a raster image (markup)")
    return data


def find_logo(s, company: dict) -> dict:
    """One company -> a company_logos row (status ok | none | error)."""
    ats, slug = company["ats"], company["slug"]
    tried = []
    try:
        url, board_status, source = None, None, "board"
        for tpl in BOARD_PAGES.get(ats, []):
            _pace(ats)
            r = s.get(tpl.format(s=slug), timeout=30)
            board_status = r.status_code
            if r.status_code == 200:
                url = board_logo_url(ats, r.text[:600_000])
                # The company's own board redirected to the company's own careers site (Greenhouse -> careers.<co>,
                # 2026-12-18): that site's touch icon is the company's icon, chosen by the company itself.
                if not url and urlparse(r.url).hostname and not _is_ats_host(urlparse(r.url).hostname):
                    url = site_icon_url(r.url, r.text[:300_000])
                    source = "site_icon" if url else source
                break
        if board_status in (403, 429) or (board_status or 0) >= 500:
            # blocked or failing (Greenhouse answered 403 to its board pages on 2026-12-18): retry later; never
            # record "no logo" for a page we could not read
            return {"status": "error", "error": f"board page HTTP {board_status}"}
        if not url and company.get("website"):
            home = company["website"] if company["website"].startswith("http") else f"https://{company['website']}"
            r = s.get(home, timeout=30)
            if r.status_code == 200:
                url = site_icon_url(r.url, r.text[:300_000])
                source = "site_icon"
        if not url:
            return {"status": "none", "error": None}
        tried.append(url)
        if ats in MIN_GAP_S and source == "board":
            _pace(ats)
        png, w, h = to_png(_download(s, url))
        return {"status": "ok", "source": source, "source_url": url, "image": png, "width": w, "height": h}
    except Exception as e:                           # recorded, retried on a later run
        status = "none" if isinstance(e, ValueError) else "error"
        return {"status": status, "source_url": tried[-1] if tried else None,
                "error": f"{type(e).__name__}: {e}"[:300]}


def save(company_id: int, row: dict) -> None:
    with db.connect() as conn:
        conn.execute("""INSERT INTO company_logos (company_id, status, source, source_url, content_type, image, width,
                                                   height, error, fetched_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now())
                        ON CONFLICT (company_id) DO UPDATE SET status = EXCLUDED.status, source = EXCLUDED.source,
                          source_url = EXCLUDED.source_url, content_type = EXCLUDED.content_type,
                          image = EXCLUDED.image, width = EXCLUDED.width, height = EXCLUDED.height,
                          error = EXCLUDED.error, fetched_at = now()""",
                     (company_id, row["status"], row.get("source"), row.get("source_url"),
                      "image/png" if row["status"] == "ok" else None, row.get("image"), row.get("width"),
                      row.get("height"), row.get("error")))


def todo(limit: int | None, exclude_ats: list[str] | None = None) -> list[dict]:
    """Active companies with no logo row, an error row, or a row older than REFRESH_DAYS."""
    with db.connect() as conn:
        return conn.execute(f"""SELECT c.id, c.name, c.ats, c.slug, c.website FROM companies c
                                LEFT JOIN company_logos l ON l.company_id = c.id
                                WHERE c.status = 'active' AND NOT (c.ats = ANY(%s))
                                  AND (l.company_id IS NULL OR l.status = 'error'
                                       OR l.fetched_at < now() - interval '{REFRESH_DAYS} days')
                                ORDER BY c.id {'LIMIT %s' if limit else ''}""",
                            (exclude_ats or [], limit) if limit else (exclude_ats or [],)).fetchall()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--max-minutes", type=float)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--keep-awake", action="store_true")
    ap.add_argument("--exclude-ats", nargs="*", default=[],
                    help="skip these boards (e.g. workable while the worker is fetching its details)")
    a = ap.parse_args(argv)
    if a.keep_awake:
        keep_awake()
    companies = todo(a.limit, a.exclude_ats)
    deadline = time.monotonic() + a.max_minutes * 60 if a.max_minutes else None
    print(f"companies to check: {len(companies)}", flush=True)
    s = session()
    counts: dict[str, int] = {}

    def one(c):
        if deadline and time.monotonic() > deadline:
            return c, None
        return c, find_logo(s, c)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, f in enumerate(as_completed([ex.submit(one, c) for c in companies]), 1):
            c, row = f.result()
            if row is None:
                counts["deferred"] = counts.get("deferred", 0) + 1
                continue
            save(c["id"], row)
            key = f"{row['status']}:{row.get('source') or '-'}" if row["status"] == "ok" else row["status"]
            counts[key] = counts.get(key, 0) + 1
            if i % 50 == 0:
                print(f"  {i}/{len(companies)} {counts}", flush=True)
    print(f"done: {counts}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
