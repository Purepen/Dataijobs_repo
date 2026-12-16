"""LLM classifier plumbing (PLAN 4.1–4.2) with a fake client: no network, no cost.
Rows written here use a 'zz dataijob test' title prefix and are deleted in teardown, so test data never stays in
the production cache (GUARDRAILS 4.x: test data reaching production)."""
import json
import types

import pytest

from dataijob import classify_llm as L, config, db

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
            c.execute("DELETE FROM llm_cache WHERE title_norm LIKE %s OR model = %s", (PREFIX + "%", FAKE_MODEL))
            c.execute("DELETE FROM llm_usage WHERE model = %s", (FAKE_MODEL,))
    wipe()
    yield
    wipe()


def _titles(n):
    return [f"{PREFIX} {i} Research Engineer - Inference" for i in range(n)]   # rules say ambiguous


def test_second_pass_hits_cache_with_zero_calls(clean):
    def answers(prompt):
        n = prompt.count("\n")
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
        n = c.execute("SELECT count(*) AS n FROM llm_cache WHERE title_norm LIKE %s", (PREFIX + "%",)).fetchone()["n"]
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
