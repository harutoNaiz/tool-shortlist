import math

import numpy as np
import pytest

from tool_shortlist import glossary, retrieve
from tool_shortlist.spec import Card, Param
from tool_shortlist.text import tokens


def naive_bm25(docs, query, k1=1.2, b=0.75):
    n, avg = len(docs), sum(map(len, docs)) / len(docs)
    out = []
    for d in docs:
        s = 0.0
        for q in query:
            df = sum(q in x for x in docs)
            tf = d.count(q)
            if df and tf:
                idf = math.log((n - df + 0.5) / (df + 0.5) + 1)
                s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / avg))
        out.append(s)
    return np.array(out)


def test_bm25_matches_the_formula():
    docs = [["refund", "charge", "money"], ["customer", "email", "customer"], ["refund"], ["payout", "bank", "money", "x"]]
    for q in (["refund"], ["money", "customer"], ["customer", "customer"], ["nothing"]):
        assert np.allclose(retrieve.BM25(docs).scores(q), naive_bm25(docs, q))


CARDS = [
    Card("PostRefunds", "POST", "/v1/refunds", "Create a refund", "Refund a charge that was paid.", [Param("charge", "body", False, "string", "")]),
    Card("GetRefunds", "GET", "/v1/refunds", "List all refunds", "Returns refunds.", []),
    Card("PostCustomers", "POST", "/v1/customers", "Create a customer", "Creates a new customer object.", []),
    Card("DeleteCustomersCustomer", "DELETE", "/v1/customers/{customer}", "Delete a customer", "Permanently deletes a customer.",
         [Param("customer", "path", True, "string", "")]),
    Card("PostPayouts", "POST", "/v1/payouts", "Create a payout", "Send funds to your bank account.", []),
]


@pytest.mark.parametrize("name", retrieve.STRATEGIES)
def test_every_strategy_returns_a_full_permutation(name):
    s = retrieve.build(name, CARDS, groups=1)
    for q in ("create a refund", "zzz", "delete customer cus_1"):
        r = s.rank(q)
        assert sorted(r) == list(range(len(CARDS)))


@pytest.mark.parametrize("name", ("bm25", "char", "router_bm25", "hybrid"))
def test_api_words_find_the_operation(name):
    s = retrieve.build(name, CARDS, groups=1)
    assert CARDS[s.rank("create a refund")[0]].group == "refunds"
    assert CARDS[s.rank("send funds to the bank")[0]].name == "PostPayouts"


def test_glossary_bridges_user_words():
    raw, gl = retrieve.build("bm25", CARDS), retrieve.build("bm25+glossary", CARDS)
    q = "give the shopper their money back"
    assert CARDS[gl.rank(q)[0]].group == "refunds"
    assert raw.index.scores(tokens(q)).max() == 0  # without it, no card shares a word with the request
    assert CARDS[gl.rank("erase buyer cus_Ab1 from our records")[0]].name == "DeleteCustomersCustomer"


def test_id_prefixes_expand_and_unknown_ones_do_not():
    assert glossary.expand_request("refund pi_3Ab and in_1X").endswith("payment intent invoice")
    assert glossary.expand_request("tagged with order_id 7781") == "tagged with order_id 7781"
    assert glossary.expand_request("sub_sched_1A").endswith("subscription schedule")


def test_router_keeps_top_groups_first():
    s = retrieve.RouterBM25([retrieve.card_text(c) for c in CARDS], [c.group for c in CARDS], groups=1)
    top = s.rank("list all refunds")
    assert {CARDS[i].group for i in top[:2]} == {"refunds"}


def test_tokens_drop_stopwords_and_plurals():
    assert tokens("What are the refunds for my Customers?") == ["refund", "customer"]


def test_v2_stemmer_joins_inflections_and_keeps_short_words():
    from tool_shortlist.text import stem_v2, tokens_v2
    assert stem_v2("creating") == stem_v2("create") == stem_v2("created")
    assert stem_v2("shipped") == "ship" and stem_v2("string") == "string" and stem_v2("need") == "need"
    assert tokens_v2("redirectToCheckout") == ["redirect", "checkout"]


def test_sdk_aliases_expand_whole_phrases_only():
    from tool_shortlist import sdk_aliases
    assert sdk_aliases.expand("pass metadata through redirectToCheckout").endswith("checkout session create")
    assert sdk_aliases.expand("telements") == "telements"


def test_fixed_strategies_build():
    for name in retrieve.FIXED:
        s = retrieve.build(name, CARDS, groups=1)
        assert sorted(s.rank("creating a refund")) == list(range(len(CARDS)))
