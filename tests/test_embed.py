"""Embedding baseline without the model: ranking, fusion and the RAM gate. The real run is `python -m tool_shortlist
embed` (CI runs it too); these tests need neither the 133 MB model nor 1.5 GB of free RAM."""
from types import SimpleNamespace

import numpy as np
import pytest

from tool_shortlist import embed
from tool_shortlist.guard import ResourceError


class FakeEmbedder:
    """Bag-of-letters vectors: deterministic, normalised, good enough to test ranking plumbing."""

    def encode(self, texts, batch=16, guard=None):
        out = []
        for t in texts:
            t = t.removeprefix(embed.QUERY_PREFIX).lower()
            v = np.array([t.count(c) for c in "abcdefghijklmnopqrstuvwxyz"], dtype=float) + 1e-6
            out.append(v / np.linalg.norm(v))
        return np.vstack(out)


def test_embed_strategy_ranks_every_card_once():
    docs = ["refund a charge", "create a customer", "list invoices"]
    s = embed.EmbedStrategy(FakeEmbedder(), docs)
    ranked = s.rank("create a customer")
    assert sorted(ranked) == [0, 1, 2] and ranked[0] == 1 and s.build_ms >= 0


def test_ram_gate_refuses_to_load_below_start_floor(monkeypatch):
    monkeypatch.setattr(embed.psutil, "virtual_memory", lambda: SimpleNamespace(available=1.2 * 2**30))
    with pytest.raises(ResourceError):
        embed.Embedder()


def test_model_is_pinned():
    assert len(embed.REVISION) == 40 and all(len(h) == 64 for h in embed.SHA.values())
    assert embed.REPO == "BAAI/bge-small-en-v1.5"
