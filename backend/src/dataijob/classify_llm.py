"""Claude (Haiku) for titles the rules call ambiguous (PLAN 4.1–4.2, D4).

Request shape, model id and error classes come from the claude-api skill (read 2026-12-16), not memory:
  model claude-haiku-5-5 ($0.10 / $0.50 per 1M tokens), output_config {"effort": "low", "format": json_schema},
  SDK retries 429/5xx itself (max_retries default 2), typed exceptions.
Only is_data_ai and role are asked; seniority stays with the rules (99.3 % on the golden set, stage 3.5).

Order of resolution per title: rules -> llm_cache -> API. Every API call is ledgered (llm_usage) and refused when
the day's cap is reached or no cap is configured. Answers outside the taxonomy are rejected and counted, never stored.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import anthropic

from . import config, db, taxonomy
from .classify_rules import AMBIGUOUS, RuleResult, classify as rules_classify

MODEL = "claude-haiku-5-5"
BATCH = 25
MAX_INPUT_TOKENS = 4000        # per call; a 25-title batch plus the system prompt is far below this
MAX_OUTPUT_TOKENS = 2048
ROLE_ENUM = sorted(taxonomy.ROLE_KEYS) + ["none"]

SYSTEM = """You classify job titles for Dataijob, a job board for data and AI roles.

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
    """Cache key (4.2): lowercase, punctuation and whitespace collapsed."""
    return re.sub(r"[^a-z0-9+#]+", " ", (title or "").lower()).strip()


def _client() -> anthropic.Anthropic:
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _today():
    return datetime.now(timezone.utc).date()


def _reserve(conn, cap: int | None) -> None:
    if cap is None:
        raise CapReached("LLM_DAILY_CAP is not configured; refusing to call the API (set it from the 4.4 estimate)")
    row = conn.execute("SELECT COALESCE(SUM(calls), 0) AS n FROM llm_usage WHERE day = %s", (_today(),)).fetchone()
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


def _call(client, titles: list[str], model: str = MODEL) -> tuple[dict[int, tuple[bool, str | None]], dict]:
    """One API call for <= BATCH titles. Returns ({index: (is_data_ai, role)}, stats). Raises on API errors."""
    lines = "\n".join(f"{i}. {t}" for i, t in enumerate(titles, 1))
    resp = client.messages.create(
        model=model, max_tokens=MAX_OUTPUT_TOKENS, system=SYSTEM,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": f"Classify these {len(titles)} job titles:\n{lines}"}],
    )
    u = resp.usage
    stats = {"in": u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0),
             "out": u.output_tokens, "stop": resp.stop_reason, "request_id": resp._request_id}
    if stats["in"] > MAX_INPUT_TOKENS:
        raise RuntimeError(f"LLM call used {stats['in']} input tokens (> {MAX_INPUT_TOKENS})")
    if resp.stop_reason != "end_turn":                      # refusal / max_tokens: nothing trustworthy to parse
        return {}, {**stats, "rejected": len(titles)}
    text = next(b.text for b in resp.content if b.type == "text")
    out = {}
    for r in json.loads(text).get("results", []):
        i, role = r.get("id"), r.get("role")
        if not isinstance(i, int) or not 1 <= i <= len(titles) or i in out:
            continue                                         # unknown or duplicate id
        if r.get("is_data_ai") is True and role in taxonomy.ROLE_KEYS:
            out[i] = (True, role)
        elif r.get("is_data_ai") is False:
            out[i] = (False, None)
        # else: "yes" with role "none", or a role outside the taxonomy -> rejected, not stored
    return out, {**stats, "rejected": len(titles) - len(out)}   # anything not accepted (incl. missing ids)


def classify_titles(titles: list[str], *, cap: int | None = None, client=None, model: str = MODEL) -> dict[str, Label]:
    """Labels for every title: rules first, then the cache, then Claude in batches of BATCH.
    `cap` defaults to config.LLM_DAILY_CAP. Titles the API could not label are absent from the result.
    `model` is ledgered and cached as given; tests pass a fake name so their rows can be deleted."""
    cap = config.LLM_DAILY_CAP if cap is None else cap
    result: dict[str, Label] = {}
    pending: dict[str, list[str]] = {}                       # norm -> original titles
    for t in titles:
        r: RuleResult = rules_classify(t)
        if r.is_data_ai != AMBIGUOUS:
            result[t] = Label(r.is_data_ai == "yes", r.role, "rules")
        else:
            pending.setdefault(norm_title(t), []).append(t)
    if not pending:
        return result
    with db.connect() as conn:
        cached = conn.execute("SELECT title_norm, is_data_ai, role FROM llm_cache WHERE title_norm = ANY(%s)",
                              (list(pending),)).fetchall()
        for row in cached:
            for t in pending.pop(row["title_norm"]):
                result[t] = Label(row["is_data_ai"], row["role"], "cache")
        keys = list(pending)
        client = client or (_client() if keys else None)
        for start in range(0, len(keys), BATCH):
            chunk = keys[start:start + BATCH]
            _reserve(conn, cap)
            answers, st = _call(client, [pending[k][0] for k in chunk], model)
            _ledger(conn, model=model, in_tok=st["in"], out_tok=st["out"], titles=len(chunk), rejected=st["rejected"])
            for idx, (is_yes, role) in answers.items():
                k = chunk[idx - 1]
                conn.execute("""INSERT INTO llm_cache (title_norm, is_data_ai, role, model) VALUES (%s, %s, %s, %s)
                                ON CONFLICT (title_norm) DO NOTHING""", (k, is_yes, role, model))
                for t in pending[k]:
                    result[t] = Label(is_yes, role, "llm")
            conn.commit()
    return result
