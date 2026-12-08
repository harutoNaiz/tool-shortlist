"""The external Stack Overflow set: every sampled title labelled exactly once, labels valid, attribution kept."""
import json

from tool_shortlist import tasks

RAW = [json.loads(x) for x in tasks.SO_RAW.read_text(encoding="utf-8").splitlines()]
LABELS = json.loads(tasks.SO_LABELS.read_text(encoding="utf-8"))
DROP_REASONS = {"sdk_or_setup", "frontend", "app_code_not_stripe", "vendor_or_policy", "webhook_or_cli_plumbing"}


def test_every_title_labelled_once_with_a_known_kind():
    assert len(RAW) == 160 and len({r["so_id"] for r in RAW}) == 160
    assert set(LABELS) == {r["id"] for r in RAW}
    for k, v in LABELS.items():
        assert v["label"] in ("op", "no_single_op", "drop"), k
        if v["label"] == "op":
            assert v["gold"], k
        elif v["label"] == "drop":
            assert v["why"] in DROP_REASONS, k
        else:
            assert v["why"], k


def test_gold_operations_exist(by_name):
    for k, v in LABELS.items():
        for g in v.get("gold", []):
            assert g in by_name, (k, g)


def test_attribution_and_licence_follow_the_post_date():
    for r in RAW:
        assert r["link"] == f"https://stackoverflow.com/q/{r['so_id']}"
        want = "CC BY-SA 2.5" if r["created"] < "2011-04-08" else "CC BY-SA 3.0" if r["created"] < "2018-05-02" else "CC BY-SA 4.0"
        assert r["licence"] == want  # tags may show a synonym: so094 came back tagged only stripe.net


def test_loader_returns_only_single_operation_titles():
    rows = tasks.load_stackoverflow()
    assert len(rows) == sum(v["label"] == "op" for v in LABELS.values()) == 43
    assert all(r["split"] == "stackoverflow" and r["gold"] for r in rows)
