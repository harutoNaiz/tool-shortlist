import json

import pytest

from tool_shortlist import guard, llm, report, spec, tier
from tool_shortlist.spec import Card, Param

CARD = Card("PostRefunds", "POST", "/v1/refunds", "Create a refund", "<p>Refund a <a href='x'>charge</a>.</p>",
            [Param("charge", "body", False, "string", "The charge"), Param("amount", "body", False, "integer", "")])
LONG = Card("PostTestHelpersIssuingPersonalizationDesignsPersonalizationDesignActivate", "POST", "/v1/x", "Activate", "", [])


def test_tool_schema_is_openai_shaped_and_names_fit():
    s = spec.tool_schema(CARD)
    assert s["type"] == "function" and s["function"]["name"] == "PostRefunds"
    assert s["function"]["parameters"]["properties"]["amount"] == {"type": "integer"}
    name = spec.tool_name(LONG.name)
    assert len(name) <= 64 and name == spec.tool_name(LONG.name) and name != LONG.name[:64]


def test_clean_strips_markup():
    assert spec.clean("<p>Refund a [charge](/docs) &amp; more</p>") == "Refund a charge & more"


def test_args_match_normalises():
    assert llm.args_match({"amount": 149900, "currency": "inr"}, {"amount": "149900", "currency": "INR", "x": 1})
    assert llm.args_match({"inclusive": False}, {"inclusive": False})
    assert not llm.args_match({"inclusive": False}, {})
    assert llm.args_match({"enabled_events": ["a", "b"]}, {"enabled_events": ["b", "a"]})
    assert not llm.args_match({"customer": "cus_1"}, {"customer": "cus_2"})


def test_select_maps_short_names_back_and_scores():
    task = {"id": "t1", "text": "activate it", "gold": [LONG.name]}
    pick = llm.Scripted(lambda req, offered: (offered[1], {}))
    out = llm.select(pick, task, [CARD, LONG], usd_in=1.0, usd_out=1.0)
    assert out["correct"] and out["offered"] and out["in_shortlist"] and out["usd"] > 0
    none = llm.select(llm.Scripted(lambda r, o: ("", {})), task, [CARD, LONG])
    assert none["no_call"] and not none["correct"]
    rogue = llm.select(llm.Scripted(lambda r, o: ("DeleteEverything", {})), task, [CARD, LONG])
    assert not rogue["offered"] and not rogue["correct"]


def test_args_are_checked_only_when_the_tool_is_right():
    task = {"id": "t2", "text": "refund ch_1", "gold": ["PostRefunds"], "args": {"charge": "ch_1"}}
    ok = llm.select(llm.Scripted(lambda r, o: ("PostRefunds", {"charge": "ch_1"})), task, [CARD])
    bad = llm.select(llm.Scripted(lambda r, o: ("PostRefunds", {"charge": "ch_9"})), task, [CARD])
    assert ok["args_ok"] is True and bad["args_ok"] is False


def test_summarise():
    rows = [{"in_shortlist": True, "correct": True, "args_checked": True, "args_ok": True, "no_call": False,
             "picked": "A", "offered": True, "in_tokens": 100, "usd": 0.001, "latency_ms": 10},
            {"in_shortlist": False, "correct": False, "args_checked": False, "args_ok": None, "no_call": True,
             "picked": None, "offered": False, "in_tokens": 300, "usd": 0.003, "latency_ms": 30}]
    s = tier.summarise(rows, 2)
    assert s["tool_accuracy"] == 0.5 and s["accuracy_when_offered"] == 1.0 and s["in_shortlist"] == 0.5
    assert s["usd_per_1k"] == 2.0 and s["mean_in_tokens"] == 200 and s["complete"]


def test_tier_run_end_to_end_with_a_scripted_model(cards, tmp_path):
    (tmp_path / "retrieval.json").write_text(json.dumps(
        {"chosen_for_llm": "bm25+glossary", "settings": {"bm25+glossary": {"fields": "summary+path+desc+params"}}}))
    first = llm.Scripted(lambda req, offered: (offered[0], {}))
    s = tier.run(first, "test/model", 1.0, 2.0, k=5, split="heldout", results_dir=tmp_path, max_calls=7)
    assert s["n"] == 7 and not s["complete"] and 0 <= s["tool_accuracy"] <= s["in_shortlist"] <= 1
    s2 = tier.run(first, "test/model", 1.0, 2.0, k=5, split="heldout", results_dir=tmp_path, max_calls=3)
    assert s2["n"] == 10  # resumed from the cache, then 3 more


def test_guard_trips_on_its_floors():
    with pytest.raises(guard.ResourceError):
        guard.Guard(min_free_gb=10_000)
    with pytest.raises(guard.ResourceError):
        guard.Guard(max_rss_mb=1)
    g = guard.Guard()
    assert g.summary()["peak_rss_mb"] > 0


def test_report_builds_from_committed_results(tmp_path):
    import shutil
    from conftest import ROOT
    for f in ("retrieval.json", "model_selection.json"):
        shutil.copy(ROOT / "results" / f, tmp_path / f)
    text = report.build(tmp_path)
    assert "not run (ceiling" in text and (tmp_path / "recall_vs_tokens.png").stat().st_size > 10_000
