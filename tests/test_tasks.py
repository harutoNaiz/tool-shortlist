"""The dataset rules from DATASET.md, enforced."""
import json
import subprocess
import sys

from conftest import ROOT
from tool_shortlist import tasks
from tool_shortlist.text import stem

T = tasks.load()


def test_ids_unique_and_split_is_the_hash_rule():
    sys.path.insert(0, str(ROOT / "tasks"))
    import author
    assert len({t["id"] for t in T}) == len(T) >= 300
    assert all(t["split"] == author.split_of(int(t["id"][1:])) for t in T)
    assert 0.25 < sum(t["split"] == "heldout" for t in T) / len(T) < 0.45


def test_jsonl_is_exactly_what_author_py_writes(tmp_path):
    before = (ROOT / "tasks" / "tasks.jsonl").read_text(encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "tasks" / "author.py")], check=True, capture_output=True, stdin=subprocess.DEVNULL)
    assert (ROOT / "tasks" / "tasks.jsonl").read_text(encoding="utf-8") == before


def test_every_gold_and_step_is_a_real_operation(by_name):
    for t in T:
        for op in t["gold"] + [x for s in t.get("steps") or [] for x in s]:
            assert op in by_name, (t["id"], op)


def test_no_request_reuses_its_endpoint_words(by_name):
    bad = {t["id"]: tasks.violations(t, by_name) for t in T}
    assert not {k: v for k, v in bad.items() if v}


def test_args_are_exactly_the_required_parameters(by_name):
    for t in T:
        if "args" in t:
            assert set(t["args"]) == by_name[t["gold"][0]].required, t["id"]


def test_tags_follow_the_data():
    for t in T:
        assert ("ambiguous" in t["tags"]) == (len(t["gold"]) > 1)
        assert ("multi_step" in t["tags"]) == bool(t.get("steps"))
        if t.get("steps"):
            assert any(set(t["gold"]) & set(s) for s in t["steps"]), t["id"]  # the main change is one of the steps


def test_rule_catches_inflections_and_exempts_ids():
    by = {"PostRefunds": type("C", (), {"path": "/v1/refunds"})()}
    assert tasks.violations({"gold": ["PostRefunds"], "text": "the order was refunded"}, by) == ["refunded"]
    assert tasks.violations({"gold": ["PostRefunds"], "text": "money back for re_1Refund9"}, by) == []
    assert tasks.path_words("/v1/payment_intents/{intent}/capture") == {"payment", "intent", "capture"}
    assert stem("capabilities") == "capability" and stem("address") == "address"


def test_jsonl_rows_parse():
    for line in (ROOT / "tasks" / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        json.loads(line)
