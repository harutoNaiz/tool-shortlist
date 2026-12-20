import json

from tool_shortlist import choice


def test_parse_choice_is_strict_and_deterministic():
    offered = ["PostRefunds", "GetCharges"]
    assert choice.parse_choice('{"operation": "PostRefunds"}', offered) == ("PostRefunds", "ok")
    assert choice.parse_choice('Sure!\n```json\n{"operation": " GetCharges "}\n```', offered) == ("GetCharges", "ok")
    assert choice.parse_choice('{"operation": "postrefunds"}', offered) == ("postrefunds", "not_offered")
    assert choice.parse_choice('{"operation": "PostCustomers"}', offered)[1] == "not_offered"
    assert choice.parse_choice("PostRefunds", offered) == (None, "no_json")
    assert choice.parse_choice('{"tool": "PostRefunds"}', offered)[1] == "no_json"
    assert choice.parse_choice('{"operation": 3}', offered)[1] == "no_json"
    assert choice.parse_choice('{oops {"operation": "GetCharges"}', offered) == ("GetCharges", "ok")
    assert choice.parse_choice(None, offered)[1] == "no_json"


def test_random_arm_always_contains_gold_and_is_deterministic(cards):
    names = [c.name for c in cards]
    t = {"id": "x-1", "gold": [names[5], names[9]], "text": "t"}
    a = choice.random_with_gold(t, names, 10)
    assert a == choice.random_with_gold(t, names, 10)
    assert len(a) == len(set(a)) == 10 and len(set(a) & set(t["gold"])) == 1
    assert a != choice.random_with_gold({**t, "id": "x-2"}, names, 10)


def test_arms_and_scoring_with_a_scripted_model(cards):
    by_name = {c.name: c for c in cards}
    strategies = choice.build_strategies(cards)
    task = next(t for t in choice.load_set("heldout"))
    for arm, (_, k) in choice.ARMS.items():
        offered = choice.candidates(arm, task, cards, strategies)
        assert len(offered) == k and len(set(offered)) == k
    first = choice.Scripted(lambda msg, offered: json.dumps({"operation": offered[0]}))
    row = choice.run_one(first, "glossary10", "heldout", task, cards, by_name, strategies)
    assert row["status"] == "ok" and row["n_offered"] == 10 and row["correct"] == (row["picked"] in task["gold"])
    rogue = choice.Scripted(lambda msg, offered: '{"operation": "DeleteEverything"}')
    assert not choice.run_one(rogue, "bm25_10", "heldout", task, cards, by_name, strategies)["correct"]
    # a model that always picks the true answer scores 100% on the oracle arm, and its rows are all in_candidates
    g = choice.Scripted(lambda msg, offered: json.dumps({"operation": next(o for o in offered if o in task["gold"])}))
    r = choice.run_one(g, "random10_with_gold", "heldout", task, cards, by_name, strategies)
    assert r["correct"] and r["in_candidates"]


def test_run_resumes_and_report_builds(cards, tmp_path, monkeypatch):
    monkeypatch.setattr(choice, "Guard", lambda: type("G", (), {"check": lambda self, w="": None})())  # machine-RAM floor is not under test
    first = choice.Scripted(lambda msg, offered: json.dumps({"operation": offered[0]}))
    s = choice.run(first, "test/model", "glossary10", "so_fresh", out_dir=tmp_path, max_calls=5)
    assert s["n"] == 5
    assert choice.run(first, "test/model", "glossary10", "so_fresh", out_dir=tmp_path, max_calls=3)["n"] == 8
    a = choice.run(first, "test/model", "bm25_10", "so_fresh", shard="1/2", out_dir=tmp_path)
    b = choice.run(first, "test/model", "bm25_10", "so_fresh", shard="2/2", out_dir=tmp_path)
    assert a["n"] + b["n"] == len(choice.load_set("so_fresh"))
    rows = choice.load_rows(tmp_path)
    assert len({(r["arm"], r["id"]) for r in rows}) == len(rows)
    md = choice.report_md(rows)
    assert "Stack Overflow draw 2" in md and "plain bm25, top 10" in md
    m = choice.summarise(rows)
    assert 0 <= m["right"] <= m["gold_present"] <= 1
