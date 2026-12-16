"""Pipeline stage 4: Claude labels for ambiguous candidates (identical postings grouped into one call)."""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from ..classify import llm as classify_llm
from .types import LLM_WORKERS, Candidate, RunStats


def _label(candidates: list[Candidate], classify, stats: RunStats):
    amb = [c for c in candidates if c.label is None]
    if not amb:
        return
    # Identical postings (same cache key: title + description excerpt) must go to the SAME worker: split across
    # workers they were sent twice and Claude answered differently (run 1, 2026-12-16: 3 Brex postings, one stored,
    # two dropped until run 2). One key -> one worker -> one answer, and no double payment.
    by_key: dict[str, list[Candidate]] = defaultdict(list)
    for c in amb:
        by_key[classify_llm.cache_key(c.raw.title, classify_llm.excerpt(c.raw.description_html))].append(c)
    chunks: list[list[Candidate]] = [[] for _ in range(LLM_WORKERS)]
    for i, group in enumerate(by_key.values()):
        chunks[i % LLM_WORKERS].extend(group)

    def work(chunk):
        try:
            return chunk, classify([(c.raw.title, c.raw.description_html) for c in chunk]), None
        except classify_llm.CapReached as e:
            return chunk, {}, f"cap: {e}"
        except Exception as e:                          # API outage etc.: these jobs wait for the next run
            return chunk, {}, f"{type(e).__name__}: {str(e)[:200]}"

    with ThreadPoolExecutor(max_workers=LLM_WORKERS) as ex:
        for chunk, labels, err in ex.map(work, [c for c in chunks if c]):
            if err:
                stats.totals[f"llm_error: {err[:80]}"] += 1
            for i, c in enumerate(chunk):
                c.label = labels.get(i)
                if c.label is None:
                    stats.add(f"{c.ats}:{c.slug}", "unlabelled_retry_next_run")
