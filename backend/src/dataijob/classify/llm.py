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
from ..normalise.description import role_excerpt
from .ledger import CapReached, _ledger, _reserve, _today  # noqa: F401
from .prompts import PROMPT_VERSION, PROMPTS, ROLE_ENUM, SCHEMA, SYSTEM_V1, SYSTEM_V2, SYSTEM_V3  # noqa: F401
from .rules import AMBIGUOUS, RuleResult, classify as rules_classify


MODEL = "claude-haiku-5-5"

LOG = print

BATCH = 25

MAX_INPUT_TOKENS = 4000        # per call; a 25-title batch plus the system prompt is far below this

MAX_OUTPUT_TOKENS = 2048

STRIKES = 3                      # 13.1: after 3 fall-throughs in a row a provider is skipped for that call

DESCRIPTION_CHARS = 1000         # excerpt of the cleaned description sent with the title

BATCH_CHARS = 4500               # text budget per call; 9,000 chars + prompt v2 measured 4,417 input tokens,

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

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

class OpenRouterClient:
    """Duck-typed stand-in for the Anthropic client, used only by the free-model comparison (2026-12-19).
    Free models may not honour json_schema, so the schema is also spelled out in the prompt and the reply is
    parsed leniently. The same taxonomy check as Claude's path applies to every answer."""
    provider = "openrouter"

    def __init__(self, key: str | None = None, patient: bool = True):
        import httpx
        self.key = key or config.OPENROUTER_API_KEY
        if not self.key:
            raise RuntimeError("OPENROUTER_API_KEY is not set")
        # patient (golden eval): 6 tries, up to ~4 min. In the chain (13.1): 3 tries, 5 s + 10 s, then Claude takes over.
        self.tries, self.base, self.http = (6, 8, httpx.Client(timeout=180)) if patient else \
                                           (3, 5, httpx.Client(timeout=90))

    def complete(self, model: str, system: str, user: str) -> tuple[str | None, dict]:
        import time
        body = {"model": model, "temperature": 0, "max_tokens": 8192,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "labels", "strict": True, "schema": SCHEMA}}}
        last = ""
        for attempt in range(self.tries):
            try:
                r = self.http.post(OPENROUTER_URL, json=body, headers={"Authorization": f"Bearer {self.key}"})
            except Exception as e:                                       # timeout, connection reset
                last = type(e).__name__
                time.sleep(self.base * 2 ** attempt if attempt < self.tries - 1 else 0)
                continue
            if r.status_code == 400 and "response_format" in body:      # model without structured output
                body.pop("response_format")
                continue
            if r.status_code in (429, 502, 503, 504) or (r.status_code == 200 and not r.text.strip()):
                last = f"HTTP {r.status_code}"
                time.sleep(min(60, self.base * 2 ** attempt) if attempt < self.tries - 1 else 0)
                continue
            if r.status_code != 200:
                return None, {"error": f"HTTP {r.status_code}: {r.text[:200]}"}
            j = r.json()
            if "error" in j:
                last = str(j["error"])[:200]
                time.sleep(min(60, self.base * 2 ** attempt) if attempt < self.tries - 1 else 0)
                continue
            u = j.get("usage") or {}
            ch = (j.get("choices") or [{}])[0]
            return (ch.get("message") or {}).get("content"), {
                "in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0),
                "stop": ch.get("finish_reason"), "request_id": j.get("id")}
        return None, {"error": f"gave up after retries ({last})"}

def _json_from(text: str) -> dict:
    t = text.strip()
    if "```" in t:
        t = t.split("```", 2)[1].removeprefix("json").strip()
    return json.loads(t[t.find("{"): t.rfind("}") + 1])

def _call_openrouter(client: OpenRouterClient, items, model, version):
    blocks = [f"<item id=\"{i}\">\n<title>{t}</title>" + (f"\n<description>{e}</description>" if e else "") +
              "\n</item>" for i, (t, e) in enumerate(items, 1)]
    noun = "job postings" if version >= 2 else "job titles"
    system = (PROMPTS[version] + "\n\nReply with JSON only, no prose, matching this JSON schema:\n" +
              json.dumps(SCHEMA))
    text, st = client.complete(model, system, f"Classify these {len(items)} {noun}:\n" + "\n".join(blocks))
    st = {"in": 0, "out": 0, **st}
    if text is None:
        return {}, {**st, "rejected": len(items)}
    try:
        data = _json_from(text)
    except (ValueError, IndexError):
        return {}, {**st, "rejected": len(items), "error": "unparseable reply"}
    return _accept(data, len(items)), {**st, "rejected": len(items) - len(_accept(data, len(items)))}

def _accept(data: dict, n: int) -> dict[int, tuple[bool, str | None]]:
    out = {}
    for r in data.get("results", []) if isinstance(data, dict) else []:
        i, role = r.get("id"), r.get("role")
        if not isinstance(i, int) or not 1 <= i <= n or i in out:
            continue
        if r.get("is_data_ai") is True and role in taxonomy.ROLE_KEYS:
            out[i] = (True, role)
        elif r.get("is_data_ai") is False:
            out[i] = (False, None)
    return out

def classify_nostore(jobs: list[tuple[str, str | None]], *, client, model: str,
                     version: int = PROMPT_VERSION) -> dict[int, Label]:
    """rules -> model, with no cache and no ledger: for comparing models on the golden set only. Needs no database,
    and a model's answers can never be mixed up with Claude's cached ones."""
    result: dict[int, Label] = {}
    pending: dict[str, list[int]] = {}
    items: dict[str, tuple[str, str | None]] = {}
    for pos, (title, desc) in enumerate(jobs):
        r = rules_classify(title)
        if r.is_data_ai != AMBIGUOUS:
            result[pos] = Label(r.is_data_ai == "yes", r.role, "rules")
            continue
        ex = excerpt(desc) if version >= 2 else None
        k = cache_key(title, ex, version)
        pending.setdefault(k, []).append(pos)
        items.setdefault(k, (title.strip(), ex))
    for n, chunk in enumerate(_batches(list(pending), items), 1):
        answers, st = _call_openrouter(client, [items[k] for k in chunk], model, version)
        LOG(f"  call {n}: {len(chunk)} titles, accepted {len(answers)}, stop={st.get('stop')}"
            + (f", error={st['error']}" if st.get("error") else ""))
        if str(st.get("error", "")).startswith(("HTTP 4", "gave up")):   # model gone, key refused or daily limit
            LOG("  stopping: hard error, remaining titles left unlabelled")
            break
        for idx, (is_yes, role) in answers.items():
            for pos in pending[chunk[idx - 1]]:
                result[pos] = Label(is_yes, role, "llm")
    return result

def excerpt(description_html: str | None) -> str | None:
    """≤ 1,000 chars of plain text, starting at the first capitalised role heading when there is one (4.3c)."""
    return role_excerpt(description_html, DESCRIPTION_CHARS)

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

@dataclass
class Provider:
    """One link of the chain (13.1). `fall_through` is True when the batch should go to the next provider."""
    kind: str                   # anthropic | openrouter
    model: str                  # ledgered and cached under this name
    cap: int | None
    client: object

    def call(self, items, version) -> tuple[dict, dict]:
        client = _client_for(self)
        if self.kind == "openrouter":
            answers, st = _call_openrouter(client, items, self.model, version)
            st["fall_through"] = bool(st.get("error")) or st.get("stop") == "length"
            return answers, st
        try:
            return _call(client, items, self.model, version)
        except anthropic.APIError as e:                     # last resort failing: titles wait for the next run
            return {}, {"in": 0, "out": 0, "rejected": len(items), "error": f"{type(e).__name__}",
                        "fall_through": True, "not_billed": True}

def build_chain(client=None, model: str = MODEL, cap: int | None = None) -> list[Provider]:
    """An explicit client (tests, eval) means that one Anthropic-shaped provider only, exactly as before 13.1.
    Otherwise config.LLM_CHAIN, or Claude alone when the chain is unset."""
    claude_cap = config.LLM_DAILY_CAP if cap is None else cap
    if client is not None or not config.LLM_CHAIN:
        return [Provider("anthropic", model, claude_cap, client)]
    chain = []
    for kind, m in config.LLM_CHAIN:
        if kind == "openrouter":
            chain.append(Provider(kind, m, config.OR_DAILY_CAP, None))
        elif kind == "anthropic":
            chain.append(Provider(kind, m, claude_cap, None))
        else:
            raise ValueError(f"LLM_CHAIN: unknown provider {kind!r}")
    return chain

def _client_for(p: Provider):
    if p.client is None:
        p.client = OpenRouterClient(patient=False) if p.kind == "openrouter" else _client()
    return p.client

def classify_jobs(jobs: list[tuple[str, str | None]], *, cap: int | None = None, client=None, model: str = MODEL,
                  version: int = PROMPT_VERSION, chain: list[Provider] | None = None) -> dict[int, Label]:
    """Labels by input position for (title, description_html|None) pairs: rules -> cache -> provider chain.
    Each batch goes to the first provider under its daily cap; an error, 429 or cut-off reply passes the SAME batch
    to the next (13.1). Jobs no provider could label are absent from the result and retried next run.
    `model` is ledgered and cached as given; tests pass a fake name so their rows can be deleted."""
    chain = chain if chain is not None else build_chain(client, model, cap)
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
        strikes: dict[int, int] = {}                         # consecutive fall-throughs per provider (this call)
        for chunk in _batches(keys, items):
            capped: CapReached | None = None
            tried = False
            for n, p in enumerate(chain):
                if strikes.get(n, 0) >= STRIKES and n < len(chain) - 1:
                    continue                                 # failing all run: stop paying its retry wait per batch
                try:
                    _reserve(conn, p.cap, p.model)
                except CapReached as e:
                    capped = e
                    continue
                tried = True
                answers, st = p.call([items[k] for k in chunk], version)
                if not st.get("not_billed"):
                    _ledger(conn, model=p.model, in_tok=st["in"], out_tok=st["out"], titles=len(chunk),
                            rejected=st["rejected"])
                conn.commit()
                if st.get("over_ceiling"):
                    # The billed call stays ledgered; its answers are dropped (those titles retry next run) and the
                    # other batches go on. Raising here stopped a whole labelling thread: 6,561 titles unlabelled in
                    # run 11 after three calls of 4,059-4,202 tokens (2026-12-18).
                    LOG(f"LLM call used {st['in']} input tokens (> {MAX_INPUT_TOKENS}); {len(chunk)} titles left for next run")
                    break
                if st.get("fall_through"):
                    strikes[n] = strikes.get(n, 0) + 1
                    if strikes[n] == STRIKES and n < len(chain) - 1:
                        LOG(f"LLM {p.kind} {p.model}: {STRIKES} failures in a row, skipped for the rest of this run")
                    LOG(f"LLM {p.kind} {p.model}: {st.get('error') or st.get('stop')}; passing {len(chunk)} titles on")
                    continue
                strikes[n] = 0
                for idx, (is_yes, role) in answers.items():
                    k = chunk[idx - 1]
                    conn.execute("""INSERT INTO llm_cache (title_norm, is_data_ai, role, model) VALUES (%s, %s, %s, %s)
                                    ON CONFLICT (title_norm) DO NOTHING""", (k, is_yes, role, p.model))
                    for pos in pending[k]:
                        result[pos] = Label(is_yes, role, "llm")
                conn.commit()
                break
            if not tried and capped is not None:
                raise capped                                 # every provider is at its cap (or has none set)
    return result

def classify_titles(titles: list[str], **kw) -> dict[str, Label]:
    """Title-only convenience wrapper (no descriptions)."""
    by_pos = classify_jobs([(t, None) for t in titles], **kw)
    return {titles[i]: lab for i, lab in by_pos.items()}
