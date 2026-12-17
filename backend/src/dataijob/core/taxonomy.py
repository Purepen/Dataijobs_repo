"""The single definition of Dataijob's role, seniority and region vocabularies (PLAN 3.1, D5, D6).

The API validates against these; the frontend reads the generated JSON (`python -m dataijob.core.taxonomy --export`).
Changing a slug changes public URLs (/<role-slug>-jobs), so slugs are permanent once the site is live.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Term:
    key: str        # stored in the database
    slug: str       # used in URLs
    label: str      # shown to people


ROLES: tuple[Term, ...] = (                                         # D5, user-approved 2026-12-15, in this order
    Term("data_analyst", "data-analyst", "Data Analyst"),
    Term("bi_analytics_engineer", "bi-analytics-engineer", "BI / Analytics Engineer"),
    Term("data_scientist", "data-scientist", "Data Scientist"),
    Term("data_engineer", "data-engineer", "Data Engineer"),
    Term("ml_engineer", "ml-engineer", "ML Engineer"),
    Term("ai_llm_engineer", "ai-engineer", "AI / LLM Engineer"),
    Term("mlops_ml_platform", "mlops-engineer", "MLOps / ML Platform"),
    Term("research_scientist", "research-scientist", "Research Scientist"),
    Term("data_ai_product_manager", "data-ai-product-manager", "Data / AI Product Manager"),
    Term("data_ai_leadership", "data-ai-leadership", "Data / AI Leadership"),
)

SENIORITY: tuple[Term, ...] = (                                     # D6
    Term("intern", "intern", "Intern"),
    Term("junior", "junior", "Junior"),
    Term("mid", "mid-level", "Mid-level"),
    Term("senior", "senior", "Senior"),
    Term("lead_plus", "lead", "Lead and above"),
    Term("unknown", "unspecified", "Not specified"),
)

REGIONS: tuple[Term, ...] = (                                       # D1; used by the 3.3 normaliser
    Term("remote_worldwide", "remote", "Remote, worldwide"),
    Term("us_ca", "us-canada", "US and Canada"),
    Term("uk_eu", "uk-europe", "UK and Europe"),
    Term("africa", "africa", "Africa"),
    Term("india", "india", "India"),
    Term("apac", "asia-pacific", "Asia-Pacific"),
    Term("other", "other", "Other regions"),
)

ROLE_KEYS = frozenset(t.key for t in ROLES)
SENIORITY_KEYS = frozenset(t.key for t in SENIORITY)
REGION_KEYS = frozenset(t.key for t in REGIONS)


def export() -> dict:
    return {name: [asdict(t) for t in terms] for name, terms in
            (("roles", ROLES), ("seniority", SENIORITY), ("regions", REGIONS))}


def main(argv: list[str] | None = None) -> int:
    if (sys.argv[1:] if argv is None else argv) == ["--export"]:
        print(json.dumps(export(), indent=2))
        return 0
    print("usage: python -m dataijob.core.taxonomy --export")
    return 2


if __name__ == "__main__":
    sys.exit(main())
