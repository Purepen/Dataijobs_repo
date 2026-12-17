"""Title rules on real titles (PLAN 3.2).

Every title below was copied from job_search/data/jobs.db, opened read-only, with:
    SELECT DISTINCT title FROM jobs WHERE title != ''      -- 28,878 rows on 2026-12-15
and pattern probes for agent / data entry / sales+data / annotation / analyst / scientist / ML / LLM / product manager /
head-director-vp / analytics-BI / MLOps / research / data engineer. Expected labels are the rule design's intent; the
independent, user-reviewed measure of accuracy is the golden set (3.5).
"""
import pytest

from dataijob.classify.rules import AMBIGUOUS, NO, YES, classify, seniority

CASES = [
    # (title, is_data_ai, role)
    ("Data Analyst", YES, "data_analyst"),
    ("Staff Data Analyst", YES, "data_analyst"),
    ("Sales Data Analyst", YES, "data_analyst"),
    ("Senior Data Analyst (Sales & RevOps) ", YES, "data_analyst"),
    ("Intern Data Analyst - Paris ", YES, "data_analyst"),
    ("Senior Analytics Engineer, Finance", YES, "bi_analytics_engineer"),
    ("Analytics Engineer Intern", YES, "bi_analytics_engineer"),
    ("GTM Analytics Engineer", YES, "bi_analytics_engineer"),
    ("Data Scientist - GenAI", YES, "data_scientist"),
    ("Senior Data Scientist, Audio", YES, "data_scientist"),
    ("Data Scientist Intern (2024)", YES, "data_scientist"),
    ("Data Engineer (GCP, Azure)", YES, "data_engineer"),
    ("Junior Data Engineer - Casablanca", YES, "data_engineer"),
    ("Senior Market Data Engineer", YES, "data_engineer"),
    ("Senior Machine Learning Engineer ", YES, "ml_engineer"),
    ("Applied ML Engineer -  Edge Devices", YES, "ml_engineer"),
    ("Machine Learning Engineering Intern", YES, "ml_engineer"),
    ("Software engineer, generative AI", YES, "ai_llm_engineer"),
    ("Software Engineer, ML Platform", YES, "mlops_ml_platform"),
    ("Senior MLOps Engineer - Data Ingestion - Paris", YES, "mlops_ml_platform"),
    ("Platform Engineer - AI/ML Infrastructure (Kubernetes & Terraform)", YES, "mlops_ml_platform"),
    ("Senior Research Scientist, Model Evaluation", YES, "research_scientist"),
    ("PhD GenAI Research Scientist Intern", YES, "research_scientist"),
    ("Forward Deployed Product Manager, AI Agent", YES, "data_ai_product_manager"),
    ("Senior Manager, Head of Sales Data Science & Analytics ", YES, "data_ai_leadership"),
    ("Head of AI Enablement Engineering", YES, "data_ai_leadership"),
    # out of scope despite data/AI words
    ("Data Entry Officer (Delta) - Hybrid at Moniepoint Incorporated", NO, None),
    ("Data Annotation Specialist, Data Science", NO, None),
    ("AI Trainer Image QA Evaluator", NO, None),
    ("Account Executive, Product Sales (Data Pipeline) ", NO, None),
    ("Senior Product Marketing Manager, Voice Agent", NO, None),
    ("Sr. Product Designer, AI/BI", NO, None),
    ("Intermediate Security Analyst, Vulnerability Operations  (North America)", NO, None),
    ("Senior FP&A Analyst, Cloud Hosting", NO, None),
    ("Head of Revenue Operations", NO, None),
    ("Director, People", NO, None),
    ("Senior Product Manager, Enterprise", NO, None),
    # precision regressions found by sampling rule output on 2026-12-15 (all real titles)
    ("AI Sales Engineer, EMEA", NO, None),
    ("Associate Applied (AI) Value Engineer (Nordics) - Orbit Program", NO, None),
    ("Director, Enterprise Sales (AI & Digital Natives)", NO, None),
    ("Director, AI-Enabled Fraud Prevention & Investigations", NO, None),
    ("Director, Data Partnerships", NO, None),
    ("Senior Solutions Engineer (Presales, Technical, Data and AI)", NO, None),
    ("Solutions Architect, AI/Cloudflare Developer Platform ", AMBIGUOUS, None),
    ("(Senior) AI Security Engineer (m/w/d)", AMBIGUOUS, None),
    ("Director of FP&A and Analytics", AMBIGUOUS, None),
    ("Director, AI & Data Science", YES, "data_ai_leadership"),
    ("Senior Director, Data Platform and AI", YES, "data_ai_leadership"),
    ("Applied AI Engineer, Agent Enablement ", YES, "ai_llm_engineer"),
    ("Senior/ Lead AI Deployment Engineer", YES, "ai_llm_engineer"),
    ("AI Engineer (m/w/d), Headquarter", YES, "ai_llm_engineer"),
    # dev-set findings (2026-12-16): research scientist needs an AI signal; "Head of Finance AI ..." is not data leadership
    ("Research Scientist, Life Sciences", AMBIGUOUS, None),
    ("Associate Research Scientist, Real World Evidence", AMBIGUOUS, None),
    ("Head of Finance AI Transformation", AMBIGUOUS, None),
    # data/AI words but no confident rule -> the LLM decides
    ("Research Engineer - Inference", AMBIGUOUS, None),
    ("Senior Forward Deployed Engineer (AI Agent)", AMBIGUOUS, None),
    ("Staff Product Analyst (Product-Led Growth)", AMBIGUOUS, None),
    # was AMBIGUOUS under the old rule; since 2026-12-16 an RL-team research engineer is AI research (deliberate change)
    ("Member of Technical Staff, Integration/RL Team (Research Engineer)", YES, "research_scientist"),
    ("Backend Software Engineer - Engine Team (Voice Agent)", AMBIGUOUS, None),
]


@pytest.mark.parametrize("title,expected,role", CASES)
def test_real_titles(title, expected, role):
    r = classify(title)
    assert (r.is_data_ai, r.role) == (expected, role), (title, r)


def test_at_least_forty_real_titles():
    assert len(CASES) >= 40


@pytest.mark.parametrize("title,level", [
    ("Data Scientist Intern - Paris", "intern"),
    ("Machine Learning Intern/Co-op  (Winter 2027)", "intern"),
    ("Junior Data Engineer - Casablanca", "junior"),
    ("Senior Data Engineer", "senior"),
    ("Sr. Manager, Engineering - AI/BI", "lead_plus"),
    ("Staff Machine Learning Engineer ", "lead_plus"),
    ("Principal ML Platform Engineer", "lead_plus"),
    ("Data Scientist Manager", "lead_plus"),
    ("Intermediate Security Analyst, Vulnerability Operations  (North America)", "mid"),
    ("Data Engineer", "unknown"),
    ("Senior Forward Deployed Product Manager", "senior"),        # product manager is a role, not a level
    ("Senior Engineering Manager, Grafana Frontend | USA | Remote", "lead_plus"),
])
def test_seniority(title, level):
    assert seniority(title) == level


def test_data_center_is_a_building_not_a_data_role():
    from dataijob.classify.rules import NO, YES, classify
    assert classify("VP, Data Center Solutions").is_data_ai == NO
    assert classify("Data Centre Technician").is_data_ai == NO
    assert classify("Senior Data Center Mechanical Engineer").is_data_ai == NO
    r = classify("ML Engineer, Data Center Telemetry")
    assert (r.is_data_ai, r.role) == (YES, "ml_engineer")
    assert classify("Head of Data Center Operations").seniority == "lead_plus"
