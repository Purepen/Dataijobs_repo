"""Daily ledger of LLM calls and the daily cap (4.1): every billed call is recorded before anything else."""
from __future__ import annotations

from datetime import datetime, timezone


class CapReached(RuntimeError):
    pass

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
