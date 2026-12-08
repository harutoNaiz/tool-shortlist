"""The external Stack Overflow sets ("so_tuning", drawn in P8b; "so_fresh", drawn in P8c after the fixes were frozen):
every sampled title labelled exactly once, labels valid, attribution kept, no title in both sets."""
import json

import pytest

from tool_shortlist import tasks

SETS = {k: ([json.loads(x) for x in raw.read_text(encoding="utf-8").splitlines()],
            json.loads(lab.read_text(encoding="utf-8"))) for k, (raw, lab) in tasks.EXTERNAL.items()}
SIZES = {"so_tuning": (160, 43), "so_fresh": (190, 45)}  # titles sampled, single-operation titles
DROP_REASONS = {"sdk_or_setup", "frontend", "app_code_not_stripe", "vendor_or_policy", "webhook_or_cli_plumbing"}


@pytest.mark.parametrize("split", SETS)
def test_every_title_labelled_once_with_a_known_kind(split):
    raw, labels = SETS[split]
    assert len(raw) == SIZES[split][0] and len({r["so_id"] for r in raw}) == len(raw)
    assert set(labels) == {r["id"] for r in raw}
    for k, v in labels.items():
        assert v["label"] in ("op", "no_single_op", "drop"), k
        if v["label"] == "op":
            assert v["gold"], k
        elif v["label"] == "drop":
            assert v["why"] in DROP_REASONS, k
        else:
            assert v["why"], k


def test_fresh_draw_shares_no_title_with_tuning():
    assert not {r["so_id"] for r in SETS["so_tuning"][0]} & {r["so_id"] for r in SETS["so_fresh"][0]}


@pytest.mark.parametrize("split", SETS)
def test_gold_operations_exist(by_name, split):
    for k, v in SETS[split][1].items():
        for g in v.get("gold", []):
            assert g in by_name, (k, g)


@pytest.mark.parametrize("split", SETS)
def test_attribution_and_licence_follow_the_post_date(split):
    for r in SETS[split][0]:
        assert r["link"] == f"https://stackoverflow.com/q/{r['so_id']}"
        want = "CC BY-SA 2.5" if r["created"] < "2011-04-08" else "CC BY-SA 3.0" if r["created"] < "2018-05-02" else "CC BY-SA 4.0"
        assert r["licence"] == want  # tags may show a synonym: so094 came back tagged only stripe.net


@pytest.mark.parametrize("split", SETS)
def test_loader_returns_only_single_operation_titles(split):
    rows = tasks.load_stackoverflow(*tasks.EXTERNAL[split], split=split)
    assert len(rows) == sum(v["label"] == "op" for v in SETS[split][1].values()) == SIZES[split][1]
    assert all(r["split"] == split and r["gold"] for r in rows)
