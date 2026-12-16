"""Common Crawl -> ATS board slugs (PLAN 7.1), via the columnar (Parquet) URL index, not the CDX API.

Findings that shape this (2026-12-17): the CDX API answered 504 to every ATS query (3 times on 2026-12-14, again on
2026-12-17); the Parquet index for CC-MAIN-2026-47 has 300 `subset=warc` files of ~6.2 M URLs in 4 row groups each,
sorted by `url_surtkey` (reversed host, e.g. "io,greenhouse,boards)/acme/jobs/1"). So each ATS host is one contiguous
key range: read only the row-group statistics of every file, then only the matching row groups, two columns.

Run: uv run python -m dataijob.discovery.common_crawl [--crawl CC-MAIN-2026-47]
Writes backend/data/cc_slugs_<crawl>.json  ({ats: [slug, ...]}) and prints counts per ATS.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import duckdb
import requests

from ..core import config

BASE = "https://data.commoncrawl.org/"
# SURT prefixes: one range per ATS registered domain ("," -> "-" is the next ASCII character, so [p, p[:-1]+"-") )
PREFIXES = {
    "greenhouse": ["io,greenhouse,"], "lever": ["co,lever,"], "ashby": ["com,ashbyhq,"],
    "workable": ["com,workable,"], "recruitee": ["com,recruitee,"], "personio": ["de,personio,", "com,personio,"],
    "teamtailor": ["com,teamtailor,"], "smartrecruiters": ["com,smartrecruiters,"],
}
# host -> how to read the company slug (first path segment, or the subdomain)
PATH_HOSTS = {"boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
              "jobs.lever.co": "lever", "jobs.eu.lever.co": "lever_eu", "jobs.ashbyhq.com": "ashby",
              "apply.workable.com": "workable", "jobs.smartrecruiters.com": "smartrecruiters",
              "careers.smartrecruiters.com": "smartrecruiters"}
SUBDOMAIN = [(re.compile(r"^([a-z0-9-]+)\.recruitee\.com$"), "recruitee"),
             (re.compile(r"^([a-z0-9-]+)\.jobs\.personio\.(?:de|com)$"), "personio"),
             (re.compile(r"^([a-z0-9-]+)\.teamtailor\.com$"), "teamtailor")]
NOT_SLUGS = {"", "www", "api", "app", "embed", "js", "css", "static", "assets", "images", "img", "favicon.ico",
             "robots.txt", "sitemap.xml", "jobs", "careers", "career", "j", "o", "login", "signup", "privacy",
             "terms", "help", "support", "blog", "about", "pricing", "demo", "home", "en", "de", "fr", "es"}
SLUG_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


def paths(crawl: str) -> list[str]:
    r = requests.get(f"{BASE}crawl-data/{crawl}/cc-index-table.paths.gz", timeout=60,
                     headers={"User-Agent": config.user_agent()})
    r.raise_for_status()
    return [BASE + p for p in gzip.decompress(r.content).decode().split() if "subset=warc" in p]


FAILED: list[str] = []          # files that could not be read after retries (reported, never treated as "no slugs")


def _retry(fn, u, tries: int = 3):
    """The network here drops transfers ("Transferred a partial file", 2026-12-17): retry with backoff."""
    for i in range(tries):
        try:
            return fn(u)
        except duckdb.Error as e:
            if i == tries - 1:
                FAILED.append(f"{u.rsplit('/', 1)[-1]}: {str(e)[:120]}")
                return None
            time.sleep(3 * (i + 1))


def _ranges() -> list[tuple[str, str]]:
    return [(p, p[:-1] + "-") for ps in PREFIXES.values() for p in ps]


def candidate_files(urls: list[str], workers: int = 8) -> list[str]:
    """Files with at least one row group whose url_surtkey [min, max] overlaps an ATS range (footer reads only)."""
    ranges = _ranges()

    def one(u):
        con = duckdb.connect()
        con.execute("LOAD httpfs")
        stats = con.execute(f"""SELECT stats_min_value, stats_max_value FROM parquet_metadata('{u}')
                                WHERE path_in_schema = 'url_surtkey'""").fetchall()
        return u, any(lo < hi_r and hi >= lo_r for lo, hi in stats for lo_r, hi_r in ranges)

    out = []
    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(_retry, one, u) for u in urls]):
            r = f.result()
            if r and r[1]:
                out.append(r[0])
    return sorted(out)


def extract(host: str, path: str) -> tuple[str, str] | None:
    host = (host or "").lower()
    if host in PATH_HOSTS:
        seg = (path or "/").split("/")[1] if (path or "/").count("/") >= 1 else ""
        slug = seg.split("?")[0]
        ats = PATH_HOSTS[host]
    else:
        for rx, ats in SUBDOMAIN:
            m = rx.match(host)
            if m:
                slug = m.group(1)
                break
        else:
            return None
    if slug.lower() in NOT_SLUGS or not SLUG_RX.match(slug):
        return None
    return ats, slug if ats == "smartrecruiters" else slug.lower()


def scan(files: list[str], workers: int = 4) -> dict[str, set[str]]:
    where = " OR ".join(f"(url_surtkey >= '{lo}' AND url_surtkey < '{hi}')" for lo, hi in _ranges())
    found: dict[str, set[str]] = {}

    def one(u):
        con = duckdb.connect()
        con.execute("LOAD httpfs")
        return con.execute(f"""SELECT DISTINCT url_host_name, url_path FROM read_parquet('{u}')
                               WHERE {where}""").fetchall()

    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(_retry, one, u) for u in files]):
            for host, path in f.result() or []:
                hit = extract(host, path)
                if hit:
                    found.setdefault(hit[0], set()).add(hit[1])
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--crawl", default="CC-MAIN-2026-47")
    ap.add_argument("--keep-awake", action="store_true")
    a = ap.parse_args(argv)
    if a.keep_awake:
        from .pacing import keep_awake
        keep_awake()
    duckdb.connect().execute("INSTALL httpfs")
    t = time.time()
    urls = paths(a.crawl)
    files = candidate_files(urls)
    print(f"{len(urls)} index files; {len(files)} contain an ATS key range ({time.time() - t:.0f} s)", flush=True)
    found = scan(files)
    out = {k: sorted(v) for k, v in sorted(found.items())}
    (config.DATA / f"cc_slugs_{a.crawl}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"slugs per ATS ({time.time() - t:.0f} s): " + ", ".join(f"{k} {len(v)}" for k, v in out.items()))
    print(f"files unread after retries: {len(FAILED)}" + ("".join(f"\n  {x}" for x in FAILED)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
