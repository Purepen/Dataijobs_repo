"""Is this board really this company? (PLAN 6.3)

Evidence, strongest first:
  1. domain: the candidate's website domain appears in the board's job/apply URLs or description text
  2. name: the board's own display name matches the candidate name (Greenhouse, Workable, Recruitee,
     SmartRecruiters, Teamtailor expose one; Ashby, Lever, Personio do not)
A short single-word name (<= 6 letters: "Grey", "Remote", "Copia", "Make", "Carbon") is never enough on its own:
real collisions in job_search were exactly these (greenhouse/grey is "GREY " the agency, greenhouse/remote is
"General Assembly Remote Jobs"). Without domain evidence such matches go to needs_review.
"""
from __future__ import annotations

import re

STOP = {"inc", "ltd", "llc", "gmbh", "ag", "sa", "plc", "co", "corp", "company", "the", "hq", "labs", "ai", "jobs",
        "careers", "remote", "technologies", "technology", "group", "io"}


def _tokens(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if t]


def _core(s: str) -> str:
    """Name without legal / generic suffixes, letters and digits only: 'Hugging Face, Inc.' -> 'huggingface'."""
    return "".join(t for t in _tokens(s) if t not in STOP) or "".join(_tokens(s))


def distinctive(name: str) -> bool:
    """Only non-generic words count: 'Remote Inc' (all generic) is not distinctive, 'Hugging Face' is."""
    toks = [t for t in _tokens(name) if t not in STOP]
    return len(toks) >= 2 or len("".join(toks)) >= 7


def registrable(domain_or_url: str | None) -> str | None:
    """'https://www.acme.ai/about' -> 'acme.ai' (last two labels; good enough for evidence matching)."""
    if not domain_or_url:
        return None
    host = re.sub(r"^[a-z]+://", "", domain_or_url.strip().lower()).split("/")[0].split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return None
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "org", "net", "ac", "gov"):
        return ".".join(parts[-3:])                   # acme.co.uk
    return ".".join(parts[-2:])


def verify(name: str, domain: str | None, board_name: str | None, evidence: list[str]) -> tuple[str, str]:
    """Returns (decision, reason); decision is accepted | rejected | needs_review.
    `evidence` = job URLs, apply URLs and description text from the board."""
    dom = registrable(domain)
    if dom:
        pat = re.compile(r"(?<![a-z0-9-])" + re.escape(dom) + r"(?![a-z0-9-])", re.I)
        if any(pat.search(e or "") for e in evidence):
            return "accepted", f"domain {dom} found on the board"
    if board_name:
        cb, cn = _core(board_name), _core(name)
        if cb and cn and (cb == cn or cb.startswith(cn) or cn.startswith(cb)):
            if distinctive(name):
                return "accepted", f"board name {board_name.strip()!r} matches"
            return "needs_review", f"board name {board_name.strip()!r} matches a short name; no domain evidence"
        shared = set(_tokens(board_name)) & set(_tokens(name)) - STOP
        if not shared:
            return "rejected", f"board name {board_name.strip()!r} does not match {name!r}"
        return "needs_review", f"board name {board_name.strip()!r} only partly matches {name!r}"
    if distinctive(name):
        pat = re.compile(r"\b" + re.escape(name.strip()) + r"\b", re.I)
        if sum(1 for e in evidence if pat.search(e or "")) >= 2:
            return "accepted", f"name {name!r} appears in the board's postings"
    return "needs_review", "no board name and no domain evidence"
