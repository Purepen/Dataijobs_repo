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

import anthropic

from ..core import config, db, taxonomy
from ..normalise.description import snippet
from .ledger import CapReached, _ledger, _reserve, _today  # noqa: F401
from .prompts import PROMPT_VERSION, PROMPTS, ROLE_ENUM, SCHEMA, SYSTEM_V1, SYSTEM_V2, SYSTEM_V3  # noqa: F401
from .rules import AMBIGUOUS, RuleResult, classify as rules_classify


MODEL = "claude-haiku-5-5"

BATCH = 25

MAX_INPUT_TOKENS = 4000        # per call; a 25-title batch plus the system prompt is far below this

MAX_OUTPUT_TOKENS = 2048

DESCRIPTION_CHARS = 1000         # excerpt of the cleaned description sent with the title

BATCH_CHARS = 6000               # text budget per call; 9,000 chars + prompt v2 measured 4,417 input tokens,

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

# A heading that starts the role's own section. Measured on golden v2's full texts (2026-12-17): the median ad puts
# it at character ~1,000, i.e. the old "first 1,000 characters" excerpt was mostly company boilerplate.
ROLE_HEADING = re.compile(
    r"(about (the|this) (role|position|job|opportunity|team)|the role\b|role overview|position overview|"
    r"job (description|summary|overview)|what you(’|')?ll (do|be doing|work on)|what you will (do|be doing)|"
    r"your (role|mission|responsibilities|impact)\b|in this role|responsibilities|the opportunity|the position)",
    re.I)

def _cut(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,.;:-–") + "…"

def excerpt(description_html: str | None) -> str | None:
    """≤ 1,000 chars of plain text, starting at the first capitalised role heading when there is one."""
    text = snippet(description_html, 1_000_000) if description_html else None
    if not text:
        return None
    for m in ROLE_HEADING.finditer(text):
        if text[m.start()].isupper():          # a heading ("About the role"), not prose ("sizing the opportunity")
            text = text[m.start():]
            break
    return _cut(text, DESCRIPTION_CHARS)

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
