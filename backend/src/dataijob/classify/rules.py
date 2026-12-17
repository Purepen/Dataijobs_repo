"""Title -> (is_data_ai, role, seniority) by rules (PLAN 3.2). Free and instant; runs before any model.

Design: precision first. A title gets a role only when a rule is confident; titles that mention data/AI words but match
no confident rule return "ambiguous" and go to the LLM (Day 4). Titles with no data/AI signal at all return "no".
Patterns were written against real titles from job_search/data/jobs.db (28,878 distinct; survey in PROGRESS Day 3).
Not ported: job_search's RELEVANT regex (it matched any "agent", and its README says so) and EXCLUDE_TITLE (it
dropped juniors and interns, which Dataijob lists).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

YES, NO, AMBIGUOUS = "yes", "no", "ambiguous"


@dataclass(frozen=True)
class RuleResult:
    is_data_ai: str          # yes | no | ambiguous
    role: str | None         # taxonomy.ROLES key, only when is_data_ai == "yes"
    seniority: str           # taxonomy.SENIORITY key (always decided by rules; "unknown" when the title has none)


def _rx(p: str) -> re.Pattern:
    return re.compile(p, re.I)


# Roles that are never in Dataijob's taxonomy, even when the title says "data" or "AI" (D5 = core roles; the
# "broader" option with annotation / AI trainer roles was declined on 2026-12-15).
ALWAYS_OUT = _rx(   # the work itself is not a data/AI role, whatever else the title says
    r"\bdata entry\b|\bannotat\w*|\bai trainer\b|\brater\b|\b(response|quality) evaluator\b|\blabell?er\b")
# Context words that usually mean a non-data role, but an explicit data role title overrides them
# ("Senior Data Analyst (Sales & RevOps)" is a data analyst; "Account Executive, Product Sales (Data Pipeline)" is not).
NOT_IN_SCOPE = _rx(
    r"\baccount (executive|manager|director)\b|\b(pre-?)?sales\b|\bsdr\b|\bbdr\b|\bvalue engineer\b|\bpartnerships?\b|\bfraud\b|"
    r"\bmarketing\b|\brecruit\w*|\btalent (acquisition|partner)\b|\bdesigner\b|\baccountant\b|\bpayroll\b|"
    r"\bcopywriter\b|\bcustomer (success|support)\b|\blegal\b|\bcounsel\b|\bparalegal\b"
)

DATA_AI_SIGNAL = _rx(
    r"\bdata\b|\bai\b|a\.i\.|\bml\b|\bmlops\b|\bllms?\b|\bgen ?ai\b|\bgenerative\b|machine learning|deep learning|"
    r"\bnlp\b|computer vision|\bcv engineer\b|analytics?\b|\banalyst\b|\bbi\b|business intelligence|power ?bi|tableau|"
    r"\bscientist\b|\bdata science\b|\bagents?\b|\bagentic\b|\brag\b|\binference\b|\bmodel(s|ing|ling)?\b|research engineer|"
    r"\bstatistic\w*|\betl\b|\bdbt\b|\bspark\b|\bsnowflake\b|\bdatabricks\b|forward[- ]deployed|\bprompt\b"
)

# Ordered: the first confident match wins. Leadership and product management first, because "Head of Data
# Science" and "Product Manager, ML Platform" must not fall into data_scientist / mlops.
ROLE_RULES: list[tuple[str, re.Pattern]] = [
    # the data/AI word must follow the title noun closely: "Director, AI & Data Science", "Head of Sales Data Science",
    # not "Director, Enterprise Sales (AI & Digital Natives)"
    ("data_ai_leadership", _rx(
        r"\b(head|director|vp|vice president|chief)\b(\s+of)?[\s,:\-\u2013]+(the\s+)?"
        r"((?!finance|sales|marketing|people|hr|legal|revenue|operations)\w+\s+)?"
        r"(data|ai|analytics|machine learning|ml|data science|artificial intelligence|insights|bi|applied ai)\b|"
        r"\b(cdo|caio)\b|\bchief (data|ai)\b")),
    ("data_ai_product_manager", _rx(
        r"\bproduct (manager|owner|lead)\b.*\b(data|ai|ml|machine learning|llm|gen ?ai|analytics|agents?|models?)\b|"
        r"\b(data|ai|ml|machine learning|llm|gen ?ai|analytics)\b.*\bproduct (manager|owner|lead)\b")),
    ("mlops_ml_platform", _rx(
        r"\bml ?ops\b|\bml (platform|infrastructure|infra)\b|\b(ai|ml)/ml infrastructure\b|\bai/ml (platform|infrastructure)\b|"
        r"\bmachine learning (platform|infrastructure|operations)\b|\bllm ?ops\b")),
    # "Research Scientist" alone is not enough: "Research Scientist, Life Sciences" is not an AI role (dev set,
    # 2026-12-16). It needs an AI/ML signal; otherwise the title falls through to "ambiguous" and the LLM decides.
    ("research_scientist", _rx(r"\b(ml|ai|machine learning|nlp|llm|deep learning|computer vision|genai|gen ai|"
                               r"generative|reinforcement learning|rl|robot\w*|speech|audio|vision|language model\w*|"
                               r"foundation model\w*|post-?training|pre-?training|alignment|interpretability)\b.{0,40}"
                               r"\bresearch(er| scientist| engineer)?\b|\bresearch (scientist|engineer|fellow)\b.{0,40}"
                               r"\b(ml|ai|machine learning|nlp|llm|deep learning|computer vision|genai|generative|"
                               r"reinforcement learning|rl|robot\w*|speech|audio|vision|language model\w*|"
                               r"foundation model\w*|post-?training|pre-?training|alignment|interpretability|agents?|"
                               r"model evaluation|evals?)\b")),
    ("ml_engineer", _rx(r"\b(machine learning|ml)\b.{0,20}\b(engineer|engineering|developer|intern)\b|"
                        r"\bapplied ml\b|\bcomputer vision engineer\b|\bnlp engineer\b|\bdeep learning engineer\b")),
    # "AI Engineer", "Applied AI Engineer, ...", "AI Deployment Engineer"; not "AI Security Engineer", "AI/Cloudflare Developer"
    ("ai_llm_engineer", _rx(r"\b(ai|llm|gen ?ai|generative ai|applied ai|conversational ai)\b\)?\s+"
                            r"((?!security|sales|value|solutions|support)\w+\s+)?(engineer|developer|software developer)\b|"
                            r"\b(engineer|developer)\b.{0,20}\b(llms?|gen ?ai|generative ai)\b|\bprompt engineer\b")),
    ("data_engineer", _rx(r"\b(big |market |cloud |senior |lead )?data (engineer|engineering|platform engineer)\b|"
                          r"\betl (developer|engineer)\b|\bdata pipeline engineer\b")),
    ("bi_analytics_engineer", _rx(r"\banalytics engineer\b|\bbi (engineer|developer|analyst|specialist|consultant|lead)\b|"
                                  r"\bbusiness intelligence\b|\bpower ?bi\b|\btableau (developer|engineer)\b")),
    ("data_scientist", _rx(r"\bdata scien(tist|ce)\b|\bdecision scientist\b|\bmachine learning scientist\b")),
    ("data_analyst", _rx(r"\bdata analy(st|tics analyst)\b|\banalytics (analyst|specialist|associate)\b|"
                         r"\binsights analyst\b|\breporting analyst\b|\bdata & analytics analyst\b")),
]

# "Data center / centre" is a building, not a data role ("VP, Data Center Solutions" at an HVAC company was listed as
# data leadership, 2026-12-17). The phrase is neutralised before matching, so it neither makes a title data/AI nor
# blocks one ("ML Engineer, Data Center Telemetry" still matches ml_engineer; "AI Data Center ..." stays ambiguous).
DATA_CENTER = _rx(r"\bdata[- ]?cent(er|re)s?\b")

# Leadership that survives a context word like "sales" only when it names a data *function*
# ("Head of Sales Data Science & Analytics"), not merely "AI" or "data" ("Director, AI-Enabled Fraud Prevention").
LEADERSHIP_OF_DATA_FUNCTION = _rx(
    r"\b(head|director|vp|vice president|chief)\b.{0,25}\b(data science|analytics|data engineering|machine learning|"
    r"data & analytics|business intelligence)\b")

# Analysts that are not data roles (security, finance, ...). Other analysts are ambiguous.
NON_DATA_ANALYST = _rx(r"\b(security|soc|threat|fp&a|financial|finance|credit|risk|payroll|sec|compliance|"
                       r"sales strategy|legal|tax|accounting|procurement|investment|equity|research analyst relations)\b"
                       r".{0,30}\banalyst\b|\banalyst relations\b")

SENIORITY_RULES: list[tuple[str, re.Pattern]] = [   # priority order; the first match wins
    ("intern", _rx(r"\bintern(ship)?\b|\bwerkstudent\w*|\bworking student\b|\bpraktik\w*|\bco-?op\b|\bapprentice\w*")),
    # "manager" counts only for people managers: a Product / Program / Project Manager is a role, not a level
    ("lead_plus", _rx(r"\b(lead|principal|staff|head|director|vp|vice president|chief|distinguished|fellow)\b|\bstaff\+|"
                      r"(?<!product )(?<!program )(?<!programme )(?<!project )\bmanager\b")),
    ("senior", _rx(r"\bsenior\b|\bsr\.?(?=\s|$|/)|\bsnr\b")),
    ("mid", _rx(r"\bmid([- ]level)?\b|\bintermediate\b")),
    ("junior", _rx(r"\bjunior\b|\bjr\.?(?=\s|$)|\bentry[- ]level\b|\bgraduate\b|\bnew grad\b|\btrainee\b")),
]


def seniority(title: str) -> str:
    for key, rx in SENIORITY_RULES:
        if rx.search(title):
            return key
    return "unknown"


def classify(title: str) -> RuleResult:
    t = " ".join((title or "").split())
    sen = seniority(t)
    t = DATA_CENTER.sub("facility", t)
    if not t:
        return RuleResult(NO, None, sen)
    if ALWAYS_OUT.search(t):
        return RuleResult(NO, None, sen)
    if NOT_IN_SCOPE.search(t):
        if LEADERSHIP_OF_DATA_FUNCTION.search(t):
            return RuleResult(YES, "data_ai_leadership", sen)
        for role, rx in ROLE_RULES:
            if role in ("data_analyst", "data_scientist", "data_engineer", "bi_analytics_engineer") and rx.search(t):
                return RuleResult(YES, role, sen)
        return RuleResult(NO, None, sen)
    for role, rx in ROLE_RULES:
        if rx.search(t):
            return RuleResult(YES, role, sen)
    if not DATA_AI_SIGNAL.search(t):
        return RuleResult(NO, None, sen)
    if re.search(r"\banalyst\b", t, re.I) and NON_DATA_ANALYST.search(t) and not re.search(r"\bdata\b", t, re.I):
        return RuleResult(NO, None, sen)
    return RuleResult(AMBIGUOUS, None, sen)
