"""Claude (Haiku) for titles the rules call ambiguous (PLAN 4.1–4.2, D4).

Request shape, model id and error classes come from the claude-api skill (read 2026-12-16), not memory:
  model claude-haiku-5-5 ($0.10 / $0.50 per 1M tokens), output_config {"effort": "low", "format": json_schema},
  SDK retries 429/5xx itself (max_retries default 2), typed exceptions.
Only is_data_ai and role are asked; seniority stays with the rules (99.3 % on the golden set, stage 3.5).

Order of resolution per title: rules -> llm_cache -> API. Every API call is ledgered (llm_usage) and refused when
the day's cap is reached or no cap is configured. Answers outside the taxonomy are rejected and counted, never stored.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import anthropic

from . import config, db, taxonomy
from .classify_rules import AMBIGUOUS, RuleResult, classify as rules_classify
from .normalise import snippet

MODEL = "claude-haiku-5-5"
BATCH = 25
MAX_INPUT_TOKENS = 4000        # per call; a 25-title batch plus the system prompt is far below this
MAX_OUTPUT_TOKENS = 2048
ROLE_ENUM = sorted(taxonomy.ROLE_KEYS) + ["none"]

SYSTEM_V1 = """You classify job titles for Dataijob, a job board for data and AI roles.

For each title decide:
1. is_data_ai: true only if the job's main day-to-day work is one of the roles below. Mentioning AI, data or an
   AI product is not enough: sales, marketing, support, design, recruiting, legal, finance, operations, data entry,
   data annotation, AI training/rating/evaluation work and general software engineering are false.
2. role: the single best role key when is_data_ai is true, otherwise "none".

Roles:
- data_analyst: analyses data, reporting, dashboards, product/business analytics
- bi_analytics_engineer: BI developers, analytics engineers (dbt, semantic layers), Power BI / Tableau developers
- data_scientist: statistical modelling, experimentation, data science
- data_engineer: data pipelines, warehouses, data platforms, ETL
- ml_engineer: builds, trains and ships machine learning models
- ai_llm_engineer: builds applications on LLMs / generative AI, agents, applied AI engineering
- mlops_ml_platform: ML infrastructure, ML platforms, model serving and operations
- research_scientist: ML / AI research (research scientists, research engineers doing model research)
- data_ai_product_manager: product managers / owners of data, ML or AI products
- data_ai_leadership: heads, directors, VPs and managers of data, analytics, ML or AI teams

Judge from the title alone. When the title does not establish a data/AI role, answer false.
Return one result per input id."""

SYSTEM_V2 = """You classify job postings for Dataijob, a job board for data and AI roles.

Each item has a title and, when available, the start of the job description. Decide from the main day-to-day work.
Use the description when it is given; when there is none, judge from the title alone.

For each item decide:
1. is_data_ai: true only if the main work is one of the roles below.
2. role: the single best role key when is_data_ai is true, otherwise "none".

Roles:
- data_analyst: mainly analyses data: SQL, metrics, dashboards, reporting, product/business analytics
- bi_analytics_engineer: BI developers, analytics engineers (dbt, semantic layers), Power BI / Tableau developers
- data_scientist: statistical modelling, experimentation, data science
- data_engineer: builds data pipelines, warehouses, streaming / data platforms, ETL
- ml_engineer: builds, trains and ships machine learning models
- ai_llm_engineer: builds the AI itself: LLM / generative AI features, agents, RAG, prompts, evaluations
- mlops_ml_platform: ML infrastructure, ML platforms, model serving, inference infrastructure, ML operations
- research_scientist: ML / AI research (research scientists, research engineers doing model research)
- data_ai_product_manager: product managers / owners of data, ML or AI products
- data_ai_leadership: heads, directors, VPs and managers whose team does one of the roles above

Not data/AI roles (false), even at AI companies or on AI products:
- general software, backend, frontend, full-stack, mobile or infrastructure engineering whose main work is not
  building the AI / ML / data systems themselves
- managers of general engineering teams; forward-deployed, solutions, sales, support and customer engineers
- business, financial, cost, growth, operations or marketing analysts, unless the main work is data analysis
- consultants, sales, marketing, recruiting, legal, finance, design, data entry, data annotation, AI training/rating

Listing a job that is not data/AI hurts job seekers more than missing one: if it is borderline, answer false.
Return one result per input id."""

SYSTEM_V3 = """You classify job postings for Dataijob, a job board for data and AI roles.

Each item has a title and, when available, the start of the job description. Decide from the main day-to-day work.
Use the description when it is given; when there is none, judge from the title alone.

For each item decide:
1. is_data_ai: true only if the main work is one of the roles below.
2. role: the single best role key when is_data_ai is true, otherwise "none".

Roles:
- data_analyst: mainly analyses data: SQL, metrics, dashboards, reporting, product/business analytics
- bi_analytics_engineer: BI developers, analytics engineers (dbt, semantic layers), Power BI / Tableau developers
- data_scientist: statistical modelling, experimentation, data science
- data_engineer: builds data pipelines, warehouses, streaming / data platforms, ETL
- ml_engineer: builds, trains and ships machine learning models, including on-device / embedded inference
- ai_llm_engineer: engineers who build AI systems: LLM / generative AI features, agents and agent frameworks or
  runtimes, RAG, AI libraries and SDKs, AI developer tools; includes software, full-stack and forward-deployed
  engineers when the job is building these AI systems
- mlops_ml_platform: ML / AI infrastructure and platforms, model serving, inference and model-performance systems,
  AI observability and evaluation platforms
- research_scientist: ML / AI research (research scientists, applied scientists, research engineers doing model research)
- data_ai_product_manager: product managers / owners of data, ML or AI products
- data_ai_leadership: heads, directors, VPs and managers (including engineering managers) whose team does one of the
  roles above, e.g. a data & analytics manager or a manager of an AI platform team

Not data/AI roles (false):
- engineers whose main work is general product, backend, frontend, mobile or infrastructure engineering at a company
  or on a product that uses AI, without building the AI / ML / data systems themselves
- business, financial, cost, growth, operations, GTM or business-systems analysts, unless the main work is data analysis
- consultants, architects selling or configuring products, solutions / sales / support / customer engineers
- marketing, recruiting, legal, finance, design, data entry, data annotation, AI training / rating work

If the title and description do not show that the main work is one of the roles above, answer false.
Return one result per input id."""

PROMPTS = {1: SYSTEM_V1, 2: SYSTEM_V2, 3: SYSTEM_V3}
PROMPT_VERSION = 2               # FROZEN for 4.3c by the user (2026-12-16): v2 "strict". Cache key carries the version.
DESCRIPTION_CHARS = 1000         # excerpt of the cleaned description sent with the title
BATCH_CHARS = 6000               # text budget per call; 9,000 chars + prompt v2 measured 4,417 input tokens,
                                 # 7,000 chars + prompt v3 measured 4,114 (2026-12-16)
                                 # -> over MAX_INPUT_TOKENS both times, so the budget was lowered, not the ceiling

SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "is_data_ai": {"type": "boolean"},
                    "role": {"type": "string", "enum": ROLE_ENUM},
                },
                "required": ["id", "is_data_ai", "role"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}


class CapReached(RuntimeError):
    pass


@dataclass(frozen=True)
class Label:
    is_data_ai: bool
    role: str | None
    source: str                 # rules | cache | llm


def norm_title(title: str) -> str:
    """Title part of the cache key (4.2): lowercase, punctuation and whitespace collapsed."""
    return re.sub(r"[^a-z0-9+#]+", " ", (title or "").lower()).strip()


def _client() -> anthropic.Anthropic:
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _today():
    return datetime.now(timezone.utc).date()


def _reserve(conn, cap: int | None, model: str) -> None:
    """The cap counts today's calls on this model only (test runs ledger under a fake model name)."""
    if cap is None:
        raise CapReached("LLM_DAILY_CAP is not configured; refusing to call the API (set it from the 4.4 estimate)")
    row = conn.execute("SELECT COALESCE(SUM(calls), 0) AS n FROM llm_usage WHERE day = %s AND model = %s",
                       (_today(), model)).fetchone()
    if row["n"] >= cap:
        raise CapReached(f"daily cap of {cap} LLM calls reached")


def _ledger(conn, *, model: str, in_tok: int, out_tok: int, titles: int, rejected: int) -> None:
    conn.execute(
        """INSERT INTO llm_usage (day, model, calls, input_tokens, output_tokens, titles, rejected)
           VALUES (%s, %s, 1, %s, %s, %s, %s)
           ON CONFLICT (day, model) DO UPDATE SET calls = llm_usage.calls + 1,
             input_tokens = llm_usage.input_tokens + EXCLUDED.input_tokens,
             output_tokens = llm_usage.output_tokens + EXCLUDED.output_tokens,
             titles = llm_usage.titles + EXCLUDED.titles, rejected = llm_usage.rejected + EXCLUDED.rejected""",
        (_today(), model, in_tok, out_tok, titles, rejected))


def _call(client, items: list[tuple[str, str | None]], model: str = MODEL,
          version: int = PROMPT_VERSION) -> tuple[dict[int, tuple[bool, str | None]], dict]:
    """One API call for a batch of (title, excerpt|None). Returns ({index: (is_data_ai, role)}, stats)."""
    blocks = []
    for i, (title, excerpt) in enumerate(items, 1):
        blocks.append(f"<item id=\"{i}\">\n<title>{title}</title>" +
                      (f"\n<description>{excerpt}</description>" if excerpt else "") + "\n</item>")
    noun = "job postings" if version >= 2 else "job titles"
    resp = client.messages.create(
        model=model, max_tokens=MAX_OUTPUT_TOKENS, system=PROMPTS[version],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": f"Classify these {len(items)} {noun}:\n" + "\n".join(blocks)}],
    )
    u = resp.usage
    stats = {"in": u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0),
             "out": u.output_tokens, "stop": resp.stop_reason, "request_id": resp._request_id}
    if stats["in"] > MAX_INPUT_TOKENS:                      # caller ledgers the (billed) call first, then raises
        return {}, {**stats, "rejected": len(items), "over_ceiling": True}
    if resp.stop_reason != "end_turn":                      # refusal / max_tokens: nothing trustworthy to parse
        return {}, {**stats, "rejected": len(items)}
    text = next(b.text for b in resp.content if b.type == "text")
    out = {}
    for r in json.loads(text).get("results", []):
        i, role = r.get("id"), r.get("role")
        if not isinstance(i, int) or not 1 <= i <= len(items) or i in out:
            continue                                         # unknown or duplicate id
        if r.get("is_data_ai") is True and role in taxonomy.ROLE_KEYS:
            out[i] = (True, role)
        elif r.get("is_data_ai") is False:
            out[i] = (False, None)
        # else: "yes" with role "none", or a role outside the taxonomy -> rejected, not stored
    return out, {**stats, "rejected": len(items) - len(out)}   # anything not accepted (incl. missing ids)


def excerpt(description_html: str | None) -> str | None:
    return snippet(description_html, DESCRIPTION_CHARS) if description_html else None


def cache_key(title: str, excerpt_text: str | None, version: int = PROMPT_VERSION) -> str:
    """Prompt version + normalised title + hash of the excerpt: a new prompt or a different description never
    reuses an old answer ("Software Engineer, Agents" at two companies can be different jobs)."""
    h = hashlib.sha1(excerpt_text.encode("utf-8")).hexdigest()[:12] if excerpt_text else "-"
    return f"p{version}|{norm_title(title)}|{h}"


def _batches(keys: list[str], items: dict[str, tuple[str, str | None]]) -> list[list[str]]:
    out, cur, size = [], [], 0
    for k in keys:
        t, e = items[k]
        n = len(t) + len(e or "")
        if cur and (len(cur) >= BATCH or size + n > BATCH_CHARS):
            out.append(cur)
            cur, size = [], 0
        cur.append(k)
        size += n
    return out + ([cur] if cur else [])


def classify_jobs(jobs: list[tuple[str, str | None]], *, cap: int | None = None, client=None, model: str = MODEL,
                  version: int = PROMPT_VERSION) -> dict[int, Label]:
    """Labels by input position for (title, description_html|None) pairs: rules -> cache -> Claude.
    `cap` defaults to config.LLM_DAILY_CAP. Jobs the API could not label are absent from the result.
    `model` is ledgered and cached as given; tests pass a fake name so their rows can be deleted."""
    cap = config.LLM_DAILY_CAP if cap is None else cap
    result: dict[int, Label] = {}
    pending: dict[str, list[int]] = {}                       # cache key -> input positions
    items: dict[str, tuple[str, str | None]] = {}
    for pos, (title, desc) in enumerate(jobs):
        r: RuleResult = rules_classify(title)
        if r.is_data_ai != AMBIGUOUS:
            result[pos] = Label(r.is_data_ai == "yes", r.role, "rules")
            continue
        ex = excerpt(desc) if version >= 2 else None
        k = cache_key(title, ex, version)
        pending.setdefault(k, []).append(pos)
        items.setdefault(k, (title.strip(), ex))
    if not pending:
        return result
    with db.connect() as conn:
        for row in conn.execute("SELECT title_norm, is_data_ai, role FROM llm_cache WHERE title_norm = ANY(%s)",
                                (list(pending),)).fetchall():
            for pos in pending.pop(row["title_norm"]):
                result[pos] = Label(row["is_data_ai"], row["role"], "cache")
        keys = list(pending)
        client = client or (_client() if keys else None)
        for chunk in _batches(keys, items):
            _reserve(conn, cap, model)
            answers, st = _call(client, [items[k] for k in chunk], model, version)
            _ledger(conn, model=model, in_tok=st["in"], out_tok=st["out"], titles=len(chunk), rejected=st["rejected"])
            if st.get("over_ceiling"):
                conn.commit()                                  # the billed call stays ledgered even though we stop
                raise RuntimeError(f"LLM call used {st['in']} input tokens (> {MAX_INPUT_TOKENS})")
            for idx, (is_yes, role) in answers.items():
                k = chunk[idx - 1]
                conn.execute("""INSERT INTO llm_cache (title_norm, is_data_ai, role, model) VALUES (%s, %s, %s, %s)
                                ON CONFLICT (title_norm) DO NOTHING""", (k, is_yes, role, model))
                for pos in pending[k]:
                    result[pos] = Label(is_yes, role, "llm")
            conn.commit()
    return result


def classify_titles(titles: list[str], **kw) -> dict[str, Label]:
    """Title-only convenience wrapper (no descriptions)."""
    by_pos = classify_jobs([(t, None) for t in titles], **kw)
    return {titles[i]: lab for i, lab in by_pos.items()}
