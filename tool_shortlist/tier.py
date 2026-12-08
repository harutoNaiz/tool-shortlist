"""Run the LLM tier over a split: shortlist with the strategy dev chose, offer the top k tools, score the call.
Cached per request in results/llm_<model>_k<k>.jsonl, so a run that stops can resume."""
import json
import re
from pathlib import Path

import numpy as np

from . import llm, retrieve, spec, tasks as tasks_mod
from .evaluate import RESULTS
from .guard import Guard


def slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


def chosen(results_dir: Path = RESULTS) -> tuple:
    r = json.loads((results_dir / "retrieval.json").read_text(encoding="utf-8"))
    name = r["chosen_for_llm"]
    return name, r["settings"][name]


def run(client, model: str, usd_in: float, usd_out: float, k: int = 10, split: str = "heldout",
        spec_path=None, results_dir: Path = RESULTS, max_calls: int = 1000) -> dict:
    guard = Guard()
    cards = spec.load(spec_path)
    name, settings = chosen(results_dir)
    strategy = retrieve.build(name, cards, settings["fields"], settings.get("groups", 3))
    rows = [t for t in tasks_mod.load() if split == "all" or t["split"] == split]
    cache = results_dir / f"llm_{slug(model)}_k{k}_{split}.jsonl"
    done = {}
    if cache.exists():
        done = {d["id"]: d for d in map(json.loads, cache.read_text(encoding="utf-8").splitlines()) if d}
    calls = 0
    with open(cache, "a", encoding="utf-8") as f:
        for n, t in enumerate(rows):
            if t["id"] in done:
                continue
            if calls >= max_calls:
                break
            if n % 10 == 0:
                guard.check(f"llm request {n}")
            shortlist = [cards[i] for i in strategy.rank(t["text"])[:k]]
            out = llm.select(client, t, shortlist, usd_in, usd_out)
            done[t["id"]] = out
            f.write(json.dumps(out) + "\n")
            f.flush()
            calls += 1
    summary = summarise([done[t["id"]] for t in rows if t["id"] in done], len(rows))
    summary.update({"model": model, "k": k, "split": split, "strategy": name, "usd_in": usd_in, "usd_out": usd_out,
                    "measured": True, **guard.summary()})
    (results_dir / f"llm_{slug(model)}_k{k}_{split}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def summarise(rows: list, total: int) -> dict:
    if not rows:
        return {"n": 0, "total": total}
    mean = lambda xs: round(float(np.mean(xs)), 4) if xs else None  # noqa: E731
    offered = [r for r in rows if r["in_shortlist"]]
    checked = [r for r in rows if r["args_checked"]]
    return {
        "n": len(rows), "total": total, "complete": len(rows) == total,
        "in_shortlist": mean([r["in_shortlist"] for r in rows]),
        "tool_accuracy": mean([r["correct"] for r in rows]),
        "accuracy_when_offered": mean([r["correct"] for r in offered]),
        "args_ok": mean([bool(r["args_ok"]) for r in checked]), "args_checked": len(checked),
        "no_call_rate": mean([r["no_call"] for r in rows]),
        "picked_unoffered_rate": mean([bool(r["picked"]) and not r["offered"] for r in rows]),
        "mean_in_tokens": round(float(np.mean([r["in_tokens"] for r in rows])), 1),
        "usd_per_1k": round(float(np.mean([r["usd"] for r in rows])) * 1000, 4),
        "p95_latency_ms": round(float(np.percentile([r["latency_ms"] for r in rows], 95)), 1),
    }
