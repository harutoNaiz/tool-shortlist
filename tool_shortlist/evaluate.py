"""Measure every shortlisting strategy: recall@k, prompt tokens at k, latency. Settings are tuned on the dev split
only; the held-out split is scored once with the settings dev picked."""
import json
import os
import platform
import time
from pathlib import Path

import numpy as np

from . import retrieve, spec, tasks as tasks_mod, tokens
from .guard import Guard

RESULTS = Path(__file__).resolve().parent.parent / "results"
KS = (1, 5, 10, 20)
CHECK_EVERY = 25


def gold_rank(ranking: list, names: list, gold: list):
    """1-based position of the first acceptable operation, or None if it isn't ranked at all."""
    pos = {names[i]: r for r, i in enumerate(ranking)}
    ranks = [pos[g] + 1 for g in gold if g in pos]
    return min(ranks) if ranks else None


def steps_rank(ranking: list, names: list, steps: list):
    """For a multi-step request: the k needed so that every step has an acceptable operation in the top k."""
    ranks = [gold_rank(ranking, names, alts) for alts in steps]
    return None if None in ranks else max(ranks)


class Run:
    def __init__(self, cards: list, guard: Guard):
        self.cards, self.guard = cards, guard
        self.names = [c.name for c in cards]
        self.schemas = [spec.tool_schema(c) for c in cards]
        self.card_tokens = np.array([tokens.tools_tokens([s]) for s in self.schemas])

    def prompt_tokens(self, text: str, top: list) -> int:
        """Exact enough: per-card counts plus separators (a JSON list of k objects)."""
        return tokens.count(tokens.SYSTEM) + tokens.count(text) + int(self.card_tokens[top].sum()) + len(top) + 13

    def score(self, strategy, rows: list) -> dict:
        out = []
        for n, t in enumerate(rows):
            if n % CHECK_EVERY == 0:
                self.guard.check(f"{strategy.name} request {n}")
            start = time.perf_counter()
            ranking = strategy.rank(t["text"])
            ms = (time.perf_counter() - start) * 1000
            out.append({"id": t["id"], "rank": gold_rank(ranking, self.names, t["gold"]),
                        "steps_rank": steps_rank(ranking, self.names, t["steps"]) if t.get("steps") else None,
                        "top": [self.names[i] for i in ranking[:20]], "ms": ms,
                        "tokens": {k: self.prompt_tokens(t["text"], ranking[:k]) for k in KS}})
        return summarise(out, rows)


def wilson(p: float, n: int, z: float = 1.96) -> tuple:
    """95% interval for a proportion; small external sets need it."""
    if not n:
        return (None, None)
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return (round(centre - half, 4), round(centre + half, 4))


def recall(ranks: list, k: int) -> float:
    return round(float(np.mean([r is not None and r <= k for r in ranks])), 4) if ranks else None


def summarise(scored: list, rows: list) -> dict:
    by_id = {t["id"]: t for t in rows}
    ranks = [s["rank"] for s in scored]

    def subset(pred):
        sub = [s["rank"] for s in scored if pred(by_id[s["id"]])]
        return {"n": len(sub), **{f"r@{k}": recall(sub, k) for k in KS}}

    multi = [s["steps_rank"] for s in scored if by_id[s["id"]].get("steps")]
    ms = np.array([s["ms"] for s in scored])
    return {
        "n": len(scored),
        **{f"r@{k}": recall(ranks, k) for k in KS},
        "r@10_ci95": wilson(recall(ranks, 10), len(ranks)) if ranks else (None, None),
        "mrr@20": round(float(np.mean([1 / r if r and r <= 20 else 0 for r in ranks])), 4),
        "tokens": {k: round(float(np.mean([s["tokens"][k] for s in scored])), 1) for k in KS},
        "p50_ms": round(float(np.percentile(ms, 50)), 2), "p95_ms": round(float(np.percentile(ms, 95)), 2),
        "slices": {
            "ambiguous": subset(lambda t: "ambiguous" in t["tags"]),
            "no_id": subset(lambda t: not tasks_mod.has_id(t["text"])),
            "with_id": subset(lambda t: tasks_mod.has_id(t["text"])),
            "multi_step_main": subset(lambda t: bool(t.get("steps"))),
            "multi_step_all_steps": {"n": len(multi), **{f"r@{k}": recall(multi, k) for k in KS}},
        },
        "rows": scored,
    }


def strip(m: dict) -> dict:
    return {k: v for k, v in m.items() if k != "rows"}


def run(spec_path=None, out_dir: Path = RESULTS) -> dict:
    guard = Guard()
    t0 = time.perf_counter()
    cards = spec.load(spec_path)
    rows = tasks_mod.load()
    dev = [t for t in rows if t["split"] == "dev"]
    held = [t for t in rows if t["split"] == "heldout"]
    external = {k: tasks_mod.load_stackoverflow(*v, split=k) for k, v in tasks_mod.EXTERNAL.items()}
    so = external["so_tuning"] + external["so_fresh"]  # external: never used to choose P8 settings
    r = Run(cards, guard)
    guard.check("loaded")

    # 1. tune on dev only: which card fields to index, and how many groups the router keeps
    tuning = {"fields": {}, "router_groups": {}}
    for name in ("bm25", "char"):
        for fields in retrieve.FIELDS:
            m = r.score(retrieve.build(name, cards, fields), dev)
            tuning["fields"][f"{name}:{fields}"] = {k: m[k] for k in ("r@1", "r@5", "r@10", "r@20")}
    best_fields = {name: max(retrieve.FIELDS, key=lambda f: (tuning["fields"][f"{name}:{f}"]["r@10"],
                                                            tuning["fields"][f"{name}:{f}"]["r@5"]))
                   for name in ("bm25", "char")}
    for g in (1, 2, 3, 5, 8):
        m = r.score(retrieve.build("router_bm25", cards, best_fields["bm25"], groups=g), dev)
        tuning["router_groups"][g] = {k: m[k] for k in ("r@1", "r@5", "r@10", "r@20")}
    best_g = max(tuning["router_groups"], key=lambda g: (tuning["router_groups"][g]["r@10"],
                                                          tuning["router_groups"][g]["r@5"], -g))

    # 2. every strategy with its dev-chosen settings, scored on dev and on held-out
    settings = {"bm25": {"fields": best_fields["bm25"]}, "char": {"fields": best_fields["char"]},
                "router_bm25": {"fields": best_fields["bm25"], "groups": best_g},
                "hybrid": {"fields": best_fields["bm25"]}}
    settings.update({f"{k}+glossary": v for k, v in list(settings.items())})
    settings.update({n: settings[n.removesuffix("+fix")] for n in retrieve.FIXED})  # same settings, fixes added
    strategies = []
    for name in retrieve.STRATEGIES + retrieve.FIXED:
        t_build = time.perf_counter()
        s = retrieve.build(name, cards, settings[name]["fields"], settings[name].get("groups", 3))
        guard.check(f"built {name}")
        build_ms = (time.perf_counter() - t_build) * 1000
        for split, data in (("dev", dev), ("heldout", held), *external.items()):
            m = r.score(s, data)
            strategies.append({"strategy": name, "split": split, "settings": settings[name],
                               "index_build_ms": round(build_ms, 1), **m})
    chosen = max((s for s in strategies if s["split"] == "dev" and s["strategy"] in retrieve.STRATEGIES),
                 key=lambda s: (s["r@10"], s["r@5"]))["strategy"]
    by_name = {c.name: c for c in cards}
    so_meta = {}
    for split, (raw, lab) in tasks_mod.EXTERNAL.items():
        labels = json.loads(lab.read_text(encoding="utf-8"))
        rows_x = external[split]
        worded = {t["id"] for t in rows_x if tasks_mod.violations(t, by_name)}
        so_meta[split] = {
            "titles_sampled": len(labels),
            "labels": {k: sum(v["label"] == k for v in labels.values()) for k in ("op", "no_single_op", "drop")},
            "ambiguous": sum("ambiguous" in t["tags"] for t in rows_x), "uses_an_endpoint_word": len(worded),
            "r@10_by_wording": {
                s["strategy"]: {"uses_endpoint_word": recall([r["rank"] for r in s["rows"] if r["id"] in worded], 10),
                                "no_endpoint_word": recall([r["rank"] for r in s["rows"] if r["id"] not in worded], 10)}
                for s in strategies if s["split"] == split}}

    # 3. circular control: query = the operation's own summary, i.e. what a benchmark measures when its requests
    #    reuse the API's words. Not a result; the gap between this and the real rows is the point.
    by_summary = {}
    for c in cards:
        if c.summary:
            by_summary.setdefault(c.summary, []).append(c.name)
    control_rows = [{"id": f"s{i:03d}", "text": text, "gold": gold, "tags": []}
                    for i, (text, gold) in enumerate(sorted(by_summary.items()))]
    control = {}
    for name in ("bm25", "char"):
        m = r.score(retrieve.build(name, cards, settings[name]["fields"]), control_rows)
        control[name] = {k: m[k] for k in ("n", "r@1", "r@5", "r@10", "r@20")}

    # 4. the baseline that needs no retrieval: every tool in every prompt
    all_compact = tokens.tools_tokens(r.schemas)
    full = spec.full_schema_chars(spec_path)
    all_full = sum(tokens.count(v) for v in full.values())
    guard.check("done")

    result = {
        "spec": {"source": spec.URL, "commit": spec.COMMIT, "sha256": spec.SHA256, "operations": len(cards),
                 "groups": len({c.group for c in cards}),
                 "names_over_64_chars": sorted(c.name for c in cards if len(c.name) > spec.MAX_TOOL_NAME)},
        "tasks": {"total": len(rows), "dev": len(dev), "heldout": len(held),
                  "distinct_gold_ops": len({g for t in rows for g in t["gold"]}),
                  "ambiguous": sum("ambiguous" in t["tags"] for t in rows),
                  "multi_step": sum("multi_step" in t["tags"] for t in rows),
                  "with_args": sum("args" in t for t in rows),
                  "with_id": sum(tasks_mod.has_id(t["text"]) for t in rows)},
        "stackoverflow": so_meta,
        "tuning": tuning, "settings": settings, "chosen_for_llm": chosen, "circular_control": control,
        "all_tools": {"compact_schema_tokens": all_compact + tokens.count(tokens.SYSTEM) + 12,
                      "full_spec_schema_tokens": all_full,
                      "note": "full = each operation's parameters and body schema as published, $refs unresolved"},
        "strategies": [strip(s) for s in strategies],
        "run": {"seconds": round(time.perf_counter() - t0, 1), "python": platform.python_version(),
                "machine": platform.machine(), "tokenizer": "tiktoken o200k_base", **guard.summary()},
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "retrieval.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    write_misses(out_dir, rows + so, [s for s in strategies if s["strategy"] == chosen])
    return result


def write_misses(out_dir: Path, rows: list, scored: list) -> None:
    """Every request the chosen strategy did not put in its top 10, with what it ranked instead. FAILURES.md is
    written by hand from this file."""
    by_id = {t["id"]: t for t in rows}
    lines = ["# Misses at k=10 (chosen strategy; generated)", ""]
    for s in scored:
        lines.append(f"## {s['strategy']} / {s['split']}")
        for row in s["rows"]:
            if row["rank"] is None or row["rank"] > 10:
                t = by_id[row["id"]]
                lines.append(f"- {t['id']} rank={row['rank']} gold={'|'.join(t['gold'])} :: {t['text']}")
                lines.append(f"  - top5: {', '.join(row['top'][:5])}")
        lines.append("")
    (out_dir / "misses.md").write_text("\n".join(lines), encoding="utf-8")


def run_embed(spec_path=None, out_dir: Path = RESULTS) -> dict:
    """The embedding baseline on every split. A separate run and file: it loads a model, so it has its own RAM gate
    (start at >= 1.5 GB free, abort below 1.0 GB) and a higher memory ceiling than the lexical eval."""
    from . import embed
    guard = Guard(min_free_gb=embed.FLOOR_GB, max_rss_mb=embed.MAX_RSS_MB)
    t0 = time.perf_counter()
    cards = spec.load(spec_path)
    rows = tasks_mod.load()
    splits = {"dev": [t for t in rows if t["split"] == "dev"], "heldout": [t for t in rows if t["split"] == "heldout"],
              **{k: tasks_mod.load_stackoverflow(*v, split=k) for k, v in tasks_mod.EXTERNAL.items()}}
    t_load = time.perf_counter()
    embedder = embed.Embedder()
    load_ms = (time.perf_counter() - t_load) * 1000
    guard.check("model loaded")
    r = Run(cards, guard)
    out = []
    for s in embed.strategies(cards, embedder, guard):
        for split, data in splits.items():
            m = r.score(s, data)
            build_ms = s.build_ms if isinstance(s, embed.EmbedStrategy) else s.a.build_ms  # fused: the embed half
            out.append({"strategy": s.name, "split": split, "index_build_ms": round(build_ms, 1), **strip(m)})
    result = {"model": {"repo": embed.REPO, "revision": embed.REVISION, "licence": "MIT", "runtime": "onnxruntime",
                        "sha256": embed.SHA, "query_prefix": embed.QUERY_PREFIX, "load_ms": round(load_ms, 1)},
              "strategies": out,
              "host": f"a GitHub Actions runner ({os.cpu_count()} CPUs)" if os.environ.get("GITHUB_ACTIONS")
              else f"a laptop CPU ({os.cpu_count()} logical CPUs)",
              "run": {"seconds": round(time.perf_counter() - t0, 1), "python": platform.python_version(),
                      **guard.summary()}}
    (out_dir / "embedding.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result
