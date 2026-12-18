"""LLM classifier plumbing (PLAN 4.1–4.2) with a fake client: no network, no cost.
Rows written here use a 'zz dataijob test' title prefix and are deleted in teardown, so test data never stays in
the production cache (GUARDRAILS 4.x: test data reaching production)."""
import json
import types

import pytest

from dataijob.classify import llm as L
from dataijob.core import config, db

pytestmark = pytest.mark.skipif(not config.DATABASE_URL, reason="needs the local Postgres (docker compose up -d postgres)")
PREFIX = "zz dataijob test"
FAKE_MODEL = "test-fake-model"   # ledger/cache rows under this name are deleted in teardown


class FakeClient:
    def __init__(self, answers):
        self.calls, self.answers = 0, answers
        self.messages = types.SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls += 1
        body = {"results": self.answers(kw["messages"][0]["content"])}
        return types.SimpleNamespace(
            usage=types.SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=0,
                                        cache_creation_input_tokens=0),
            stop_reason="end_turn", _request_id="fake",
            content=[types.SimpleNamespace(type="text", text=json.dumps(body))])


@pytest.fixture
def clean():
    def wipe():
        with db.connect() as c:
            c.execute("DELETE FROM llm_cache WHERE title_norm LIKE %s OR model = %s", ("%" + PREFIX + "%", FAKE_MODEL))
            c.execute("DELETE FROM llm_usage WHERE model = %s", (FAKE_MODEL,))
    wipe()
    yield
    wipe()


def _titles(n):
    return [f"{PREFIX} {i} Research Engineer - Inference" for i in range(n)]   # rules say ambiguous


def test_second_pass_hits_cache_with_zero_calls(clean):
    def answers(prompt):
        n = prompt.count("<item ")
        return [{"id": i, "is_data_ai": True, "role": "research_scientist"} for i in range(1, n + 1)]
    fake = FakeClient(answers)
    first = L.classify_titles(_titles(5), cap=10, client=fake, model=FAKE_MODEL)
    assert fake.calls == 1 and all(v.source == "llm" for v in first.values())
    second = L.classify_titles(_titles(5), cap=10, client=fake, model=FAKE_MODEL)
    assert fake.calls == 1, "second pass must not call the API"
    assert all(v.source == "cache" and v.role == "research_scientist" for v in second.values())


def test_punctuation_variants_share_a_cache_key():
    assert L.norm_title("Research Engineer - Inference") == L.norm_title("research engineer, inference ")
    assert L.norm_title("C++ Engineer") != L.norm_title("C Engineer")


def test_out_of_enum_and_missing_ids_are_rejected_not_stored(clean):
    def answers(prompt):
        return [{"id": 1, "is_data_ai": True, "role": "none"},             # yes without a role
                {"id": 2, "is_data_ai": True, "role": "data_ml_engineer"},  # not a taxonomy key
                {"id": 3, "is_data_ai": False, "role": "none"}]             # ids 4, 5 missing
    res = L.classify_titles(_titles(5), cap=10, client=FakeClient(answers), model=FAKE_MODEL)
    assert len([t for t in res if t.startswith(PREFIX)]) == 1               # only id 3 accepted
    with db.connect() as c:
        n = c.execute("SELECT count(*) AS n FROM llm_cache WHERE title_norm LIKE %s", ("%" + PREFIX + "%",)).fetchone()["n"]
    assert n == 1


def test_no_cap_configured_refuses_to_call(clean, monkeypatch):
    monkeypatch.setattr(config, "LLM_DAILY_CAP", None)
    fake = FakeClient(lambda p: [])
    with pytest.raises(L.CapReached):
        L.classify_titles(_titles(1), client=fake, model=FAKE_MODEL)
    assert fake.calls == 0


def test_rules_decided_titles_never_reach_the_api():
    fake = FakeClient(lambda p: pytest.fail("API must not be called"))
    res = L.classify_titles(["Senior Data Engineer", "Account Executive, Product Sales (Data Pipeline) "], cap=1, client=fake)
    assert {v.source for v in res.values()} == {"rules"} and fake.calls == 0


def test_fake_calls_never_touch_the_real_model_ledger(clean):
    with db.connect() as c:
        before = c.execute("SELECT COALESCE(SUM(calls),0) AS n FROM llm_usage WHERE model = %s", (L.MODEL,)).fetchone()["n"]
    L.classify_titles(_titles(2), cap=10, model=FAKE_MODEL,
                      client=FakeClient(lambda p: [{"id": 1, "is_data_ai": False, "role": "none"}]))
    with db.connect() as c:
        after = c.execute("SELECT COALESCE(SUM(calls),0) AS n FROM llm_usage WHERE model = %s", (L.MODEL,)).fetchone()["n"]
    assert after == before


def test_cache_key_changes_with_prompt_version_and_description():
    a = L.cache_key("Software Engineer, Agents", None, 2)
    assert a != L.cache_key("Software Engineer, Agents", None, 3)                       # new prompt: no reuse
    assert a != L.cache_key("Software Engineer, Agents", "Build LLM agents with RAG", 2)  # different job text
    assert L.cache_key("Software Engineer, Agents", "x", 2) == L.cache_key("software engineer - agents ", "x", 2)


def test_description_excerpt_is_sent_and_bounded(clean):
    seen = {}
    def answers(prompt):
        seen["prompt"] = prompt
        return [{"id": 1, "is_data_ai": True, "role": "ai_llm_engineer"}]
    long_html = "<p>" + "Build retrieval-augmented agents. " * 200 + "</p><script>x()</script>"
    L.classify_jobs([(f"{PREFIX} Software Engineer, Agents", long_html)], cap=5, model=FAKE_MODEL,
                    client=FakeClient(answers))
    desc = seen["prompt"].split("<description>")[1].split("</description>")[0]
    assert len(desc) <= L.DESCRIPTION_CHARS and "<p>" not in desc and "script" not in desc


def test_excerpt_starts_at_the_role_heading_not_company_boilerplate():
    html = ("<p>About Acme " + "We build things for customers and sizing the opportunity matters. " * 30 + "</p>"
            "<h3>What you'll do</h3><p>Train ranking models in PyTorch.</p>")
    ex = L.excerpt(html)
    assert ex.startswith("What you'll do") and "PyTorch" in ex       # prose "the opportunity" is not a heading
    assert L.excerpt("<p>Short ad with no headings.</p>") == "Short ad with no headings."
    assert len(L.excerpt("<p>" + "word " * 1000 + "</p>")) <= L.DESCRIPTION_CHARS


def test_batches_respect_the_text_budget():
    items = {str(i): (f"title {i}", "x" * 900) for i in range(30)}
    chunks = L._batches(list(items), items)
    assert all(sum(len(items[k][0]) + len(items[k][1]) for k in c) <= L.BATCH_CHARS for c in chunks)
    assert sum(len(c) for c in chunks) == 30


def test_over_ceiling_call_is_ledgered_and_its_titles_left_unlabelled(clean):
    # Changed deliberately 2026-12-18: an over-ceiling call no longer raises (it stopped a whole labelling thread in
    # run 11). What this test protects is unchanged: the billed call is ledgered, and nothing from it is trusted.
    class Big(FakeClient):
        def _create(self, **kw):
            r = super()._create(**kw)
            r.usage.input_tokens = L.MAX_INPUT_TOKENS + 1
            return r
    out = L.classify_titles(_titles(1), cap=5, model=FAKE_MODEL,
                            client=Big(lambda p: [{"id": 1, "is_data_ai": True, "role": "ml_engineer"}]))
    assert out == {}
    with db.connect() as c:
        row = c.execute("SELECT calls, input_tokens FROM llm_usage WHERE model = %s", (FAKE_MODEL,)).fetchone()
    assert row["calls"] == 1 and row["input_tokens"] == L.MAX_INPUT_TOKENS + 1
