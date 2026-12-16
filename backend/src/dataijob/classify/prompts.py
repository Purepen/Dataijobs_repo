"""Claude prompts and the structured-output schema for job classification (4.1, 4.3a)."""
from __future__ import annotations

from ..core import taxonomy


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

PROMPT_VERSION = 3               # v3 "inclusive": user put recall first (2026-12-16). Cache key carries the version.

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
