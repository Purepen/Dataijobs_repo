"""Public read-only API (PLAN 9.1–9.4).

Every connection runs as `dataijob_read` (SELECT only, migration 006) inside read-only transactions, so a bug here
cannot change data. Ordering everywhere is D7: `listed_at DESC NULLS LAST, id DESC`; `/jobs` returns active jobs
only. Pagination is a keyset cursor on (listed_at, id), never OFFSET, so page 50 costs what page 1 costs.
"""
from __future__ import annotations

import base64
import json
import re
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated

import psycopg
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row

from ..core import config, taxonomy
from ..normalise.description import role_excerpt

PAGE_DEFAULT, PAGE_MAX = 20, 50
SUMMARY_CHARS = 220                 # card summary: two lines on a wide card
REMOTE_TYPES = ("remote", "hybrid", "onsite", "unknown")

app = FastAPI(title="Dataijob API", version="1", docs_url="/docs", redoc_url=None)
if config.SITE_URL:                                   # 9.4: CORS limited to the site; none at all until a domain exists
    app.add_middleware(CORSMiddleware, allow_origins=[config.SITE_URL.rstrip("/")], allow_methods=["GET"])


@contextmanager
def _conn():
    if not config.DATABASE_URL:
        raise HTTPException(503, "database not configured")
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row, autocommit=True) as c:
        if config.API_DB_ROLE:                 # read-only role (migration 006); empty where roles cannot be created
            c.execute(f'SET ROLE "{config.API_DB_ROLE}"')
        c.execute("SET default_transaction_read_only = on")
        c.execute("SET statement_timeout = '5s'")
        yield c


# --- serialisation ------------------------------------------------------------------------------------------------

LIST_COLS = """j.id, j.title, j.company_name, j.location_raw, j.countries, j.regions, j.remote_type, j.salary_min,
               j.salary_max, j.salary_currency, j.salary_period, j.role, j.seniority, j.listed_at, j.posted_at,
               j.first_seen, j.content_policy, j.source, j.description,
               (SELECT l.company_id FROM company_logos l WHERE l.company_id = j.company_id AND l.status = 'ok') AS logo_id"""

_BLOCK = re.compile(r"<(/?(?:p|br|li|ul|ol|div|h[1-6]|tr|td|blockquote)\b[^>]*)>", re.I)

def _summary(description: str | None) -> str | None:
    """Card summary. A space before each block tag keeps paragraphs apart ("company! The"), without touching the
    classifier's excerpt (its text is part of the LLM cache key)."""
    return role_excerpt(_BLOCK.sub(r" <\1>", description), SUMMARY_CHARS) if description else None

def _job(r: dict) -> dict:
    out = {"id": r["id"], "title": r["title"], "company": r["company_name"], "location": r["location_raw"],
           "countries": r["countries"], "regions": r["regions"], "remote_type": r["remote_type"],
           "role": r["role"], "seniority": r["seniority"],
           "salary": None, "listed_at": _iso(r["listed_at"]), "posted_at": _iso(r["posted_at"]),
           "first_seen": _iso(r["first_seen"]), "content_policy": r["content_policy"],
           "summary": _summary(r["description"]), "logo_id": r["logo_id"]}
    if r["salary_min"] is not None or r["salary_max"] is not None:          # D9: structured fields only
        out["salary"] = {"min": _num(r["salary_min"]), "max": _num(r["salary_max"]),
                         "currency": r["salary_currency"], "period": r["salary_period"]}
    return out

def _iso(v: datetime | None) -> str | None:
    return v.isoformat() if v else None

def _num(v):
    return None if v is None else (int(v) if v == int(v) else float(v))

def _encode_cursor(r: dict) -> str:
    raw = json.dumps([_iso(r["listed_at"]), r["id"]])
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

def _decode_cursor(s: str) -> tuple[datetime | None, int]:
    try:
        ts, i = json.loads(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)))
        return (datetime.fromisoformat(ts) if ts else None), int(i)
    except Exception:
        raise HTTPException(400, "invalid cursor")


# --- filters --------------------------------------------------------------------------------------------------------

def _check(value: str | None, allowed, name: str) -> None:
    if value is not None and value not in allowed:
        raise HTTPException(422, f"unknown {name} {value!r}; allowed: {sorted(allowed)}")

def _where(q, role, seniority, region, country, remote, salary_min, company, since=None, has_salary=None
           ) -> tuple[list[str], list]:
    _check(role, taxonomy.ROLE_KEYS, "role")
    _check(seniority, taxonomy.SENIORITY_KEYS, "seniority")
    _check(region, taxonomy.REGION_KEYS, "region")
    _check(remote, REMOTE_TYPES, "remote")
    w, p = ["j.status = 'active'"], []
    if q and q.strip():
        w.append("j.search @@ websearch_to_tsquery('simple', %s)")
        p.append(q.strip())
    if role:
        w.append("j.role = %s"); p.append(role)
    if seniority:
        w.append("j.seniority = %s"); p.append(seniority)
    if region:
        w.append("j.regions @> ARRAY[%s]::text[]"); p.append(region)
    if country:
        if len(country) != 2 or not country.isalpha():
            raise HTTPException(422, "country must be an ISO 3166-1 alpha-2 code")
        w.append("j.countries @> ARRAY[%s]::text[]"); p.append(country.upper())
    if remote:
        w.append("j.remote_type = %s"); p.append(remote)
    if salary_min is not None:
        # The job's top of range (or its single figure) reaches the asked amount, in the posting's own currency
        # and period: no conversion at launch (D9 keeps salaries as the source states them).
        w.append("coalesce(j.salary_max, j.salary_min) >= %s"); p.append(salary_min)
    if company and company.strip():
        w.append("j.company_name ILIKE %s"); p.append(f"%{company.strip()}%")
    if since is not None:                               # "Today" / "This week" pages: listed on or after this instant
        w.append("j.listed_at >= %s"); p.append(since)
    if has_salary:
        w.append("(j.salary_min IS NOT NULL OR j.salary_max IS NOT NULL)")
    return w, p


# --- endpoints ------------------------------------------------------------------------------------------------------

@app.get("/healthz")
def healthz():
    with _conn() as c:
        c.execute("SELECT 1")
    return {"ok": True}


@app.get("/meta")
def meta():
    with _conn() as c:
        run = c.execute("SELECT id, finished FROM runs WHERE finished IS NOT NULL AND error IS NULL "
                        "ORDER BY finished DESC LIMIT 1").fetchone()
        n = c.execute("SELECT count(*) n FROM jobs WHERE status = 'active'").fetchone()["n"]
    return {"last_run_finished_at": _iso(run["finished"]) if run else None,
            "last_run_id": run["id"] if run else None, "active_jobs": n}


@app.get("/jobs")
def jobs(q: str | None = None, role: str | None = None, seniority: str | None = None, region: str | None = None,
         country: str | None = None, remote: str | None = None,
         salary_min: Annotated[float | None, Query(ge=0)] = None, company: str | None = None,
         since: datetime | None = None, has_salary: bool | None = None,
         cursor: str | None = None, limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT):
    if since is not None and since.tzinfo is None:
        raise HTTPException(422, "since needs a timezone, e.g. 2026-12-17T00:00:00Z")
    w, p = _where(q, role, seniority, region, country, remote, salary_min, company, since, has_salary)
    count_sql = f"SELECT count(*) n FROM jobs j WHERE {' AND '.join(w)}"      # whole result, not this page
    count_params = list(p)
    if cursor:
        ts, cid = _decode_cursor(cursor)
        if ts is None:                                  # inside the NULL tail: only older ids remain
            w.append("j.listed_at IS NULL AND j.id < %s"); p.append(cid)
        else:
            w.append("(j.listed_at < %s OR j.listed_at IS NULL OR (j.listed_at = %s AND j.id < %s))")
            p += [ts, ts, cid]
    sql = (f"SELECT {LIST_COLS} FROM jobs j WHERE {' AND '.join(w)} "
           f"ORDER BY j.listed_at DESC NULLS LAST, j.id DESC LIMIT %s")
    with _conn() as c:
        with c.transaction():
            if q and q.strip():
                # A common word matches half the jobs, so the planner picks a sequential scan, which detoasts every
                # stored tsvector (26 MB): 88 ms warm and over the 5 s timeout cold (Playwright run, 2026-12-17).
                # The GIN index answers the same count in ~15 ms.
                c.execute("SET LOCAL enable_seqscan = off")
            total = c.execute(count_sql, count_params).fetchone()["n"]
        rows = c.execute(sql, p + [limit + 1]).fetchall()
    more = len(rows) > limit
    rows = rows[:limit]
    return {"jobs": [_job(r) for r in rows], "total": total,
            "next_cursor": _encode_cursor(rows[-1]) if more else None}


@app.get("/jobs/{job_id}")
def job(job_id: int):
    """9.3: expired jobs are returned with status "expired" (the site shows "closed"), not 404. A duplicate row
    carries `dup_of`, the id of the posting the site should show instead."""
    with _conn() as c:
        r = c.execute(f"""SELECT {LIST_COLS}, j.apply_url, j.external_url, j.status, j.expired_at,
                                 j.dup_of, s.attribution, s.link_follow
                          FROM jobs j LEFT JOIN sources s ON s.key = j.source WHERE j.id = %s""",
                      (job_id,)).fetchone()
    if not r:
        raise HTTPException(404, "job not found")
    out = _job(r)
    out.update({"description": r["description"], "apply_url": r["apply_url"] or r["external_url"],
                "source_url": r["external_url"], "status": r["status"], "expired_at": _iso(r["expired_at"]),
                "dup_of": r["dup_of"],
                "attribution": ({"text": r["attribution"], "follow": bool(r["link_follow"])}
                                if r["attribution"] else None)})
    return out


@app.get("/companies")
def companies():
    """Companies with at least one active job, A–Z, for the Companies page."""
    with _conn() as c:
        rows = c.execute("""SELECT company_name AS name, count(*) AS jobs FROM jobs WHERE status = 'active'
                            AND company_name <> '' GROUP BY 1 ORDER BY lower(company_name), 1""").fetchall()
    return {"companies": [dict(r) for r in rows]}


SITEMAP_PAGE_MAX = 50_000                # the sitemaps.org limit per file


@app.get("/sitemap-jobs")
def sitemap_jobs(page: Annotated[int, Query(ge=1)] = 1,
                 size: Annotated[int, Query(ge=1, le=SITEMAP_PAGE_MAX)] = SITEMAP_PAGE_MAX):
    """Active jobs for the sitemap (PLAN 11.4): id, title (for the URL slug) and last change, newest first."""
    with _conn() as c:
        total = c.execute("SELECT count(*) n FROM jobs WHERE status = 'active'").fetchone()["n"]
        rows = c.execute("""SELECT id, title, greatest(listed_at, last_seen) AS lastmod FROM jobs
                            WHERE status = 'active' ORDER BY id LIMIT %s OFFSET %s""",
                         (size, (page - 1) * size)).fetchall()
    return {"total": total, "jobs": [{"id": r["id"], "title": r["title"], "lastmod": _iso(r["lastmod"])} for r in rows]}


@app.get("/logos/{company_id}")
def logo(company_id: int):
    """A company's stored logo (PLAN 11.7): PNG <= 128 px, re-encoded on fetch, never hot-linked."""
    with _conn() as c:
        r = c.execute("SELECT image, content_type FROM company_logos WHERE company_id = %s AND status = 'ok'",
                      (company_id,)).fetchone()
    if not r:
        raise HTTPException(404, "no logo")
    return Response(content=bytes(r["image"]), media_type=r["content_type"],
                    headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})


@app.get("/landings")
def landings():
    """Role x place combinations that have at least one active job (PLAN 11.3 landing pages, 11.4 sitemap).
    Only combinations that exist are returned, so the site never generates an empty page."""
    with _conn() as c:
        def q(sql):
            return [dict(r) for r in c.execute(sql).fetchall()]
        return {
            "role": q("""SELECT role, count(*) AS jobs FROM jobs WHERE status = 'active' AND role IS NOT NULL
                         GROUP BY 1 ORDER BY 1"""),
            "role_region": q("""SELECT role, unnest(regions) AS region, count(*) AS jobs FROM jobs
                                WHERE status = 'active' AND role IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2"""),
            "role_country": q("""SELECT role, unnest(countries) AS country, count(*) AS jobs FROM jobs
                                 WHERE status = 'active' AND role IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2"""),
            "remote_role": q("""SELECT role, count(*) AS jobs FROM jobs WHERE status = 'active' AND role IS NOT NULL
                                AND remote_type = 'remote' GROUP BY 1 ORDER BY 1"""),
        }


@app.get("/facets")
def facets():
    """Counts of active jobs per filter value, for the site's filter menus. Values come from the taxonomy so a
    filter with zero jobs still appears (with 0)."""
    with _conn() as c:
        role = {r["k"]: r["n"] for r in c.execute(
            "SELECT role k, count(*) n FROM jobs WHERE status = 'active' GROUP BY 1").fetchall()}
        sen = {r["k"]: r["n"] for r in c.execute(
            "SELECT seniority k, count(*) n FROM jobs WHERE status = 'active' GROUP BY 1").fetchall()}
        reg = {r["k"]: r["n"] for r in c.execute(
            "SELECT unnest(regions) k, count(*) n FROM jobs WHERE status = 'active' GROUP BY 1").fetchall()}
        rem = {r["k"]: r["n"] for r in c.execute(
            "SELECT remote_type k, count(*) n FROM jobs WHERE status = 'active' GROUP BY 1").fetchall()}
        cty = c.execute("SELECT unnest(countries) k, count(*) n FROM jobs WHERE status = 'active' "
                        "GROUP BY 1 ORDER BY 2 DESC, 1").fetchall()

    def terms(terms_, counts):
        return [{"key": t.key, "slug": t.slug, "label": t.label, "count": counts.get(t.key, 0)} for t in terms_]

    return {"role": terms(taxonomy.ROLES, role), "seniority": terms(taxonomy.SENIORITY, sen),
            "region": terms(taxonomy.REGIONS, reg),
            "remote": [{"key": k, "count": rem.get(k, 0)} for k in REMOTE_TYPES],
            "country": [{"key": r["k"], "count": r["n"]} for r in cty]}
