"""results/*.json -> results/RESULTS.md and results/recall_vs_tokens.png. Measured numbers and estimates are
labelled as such; LLM rows that haven't run show the ceiling the shortlist allows, never a guess."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .evaluate import KS, RESULTS  # noqa: E402
from .tier import slug  # noqa: E402
from .tokens import OUT_TOKENS_EST, usd_per_1k  # noqa: E402

# reference palette slots 1-4 (validated order); text stays in ink colours, never the series colour
HUE = {"bm25": "#257de0", "char": "#f47230", "router_bm25": "#00b894", "hybrid": "#f2a600"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def money(x):
    return f"${x:.4f}" if x < 0.1 else f"${x:.2f}"


def load(results_dir: Path):
    r = json.loads((results_dir / "retrieval.json").read_text(encoding="utf-8"))
    sel = json.loads((results_dir / "model_selection.json").read_text(encoding="utf-8"))
    llm = {}
    for p in results_dir.glob("llm_*_k*_*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        llm[(d["model"], d["k"], d["split"])] = d
    return r, sel, llm


def plot(r: dict, path: Path) -> None:
    rows = [s for s in r["strategies"] if s["split"] == "heldout" and not s["strategy"].endswith("+fix")]
    fig, ax = plt.subplots(figsize=(8.2, 4.8), dpi=130)
    for s in rows:
        base, gloss = s["strategy"].split("+")[0], "+" in s["strategy"]
        xs = [s["tokens"][str(k)] if str(k) in s["tokens"] else s["tokens"][k] for k in KS]
        ys = [s[f"r@{k}"] * 100 for k in KS]
        ax.plot(xs, ys, color=HUE[base], lw=2 if gloss else 1.4, ls="-" if gloss else (0, (4, 3)),
                marker="o", ms=5 if gloss else 4, mec="white", mew=1, label=s["strategy"], zorder=3 if gloss else 2)
    best = max(rows, key=lambda s: s["r@10"])
    for k in KS:
        x = best["tokens"][str(k)] if str(k) in best["tokens"] else best["tokens"][k]
        ax.annotate(f"k={k}", (x, best[f"r@{k}"] * 100), textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=8, color=INK2)
    allt = r["all_tools"]["compact_schema_tokens"]
    ax.scatter([allt], [100], s=46, color=INK2, zorder=4, edgecolor="white", linewidth=1)
    ax.annotate(f"all {r['spec']['operations']} tools in the prompt\n(tool always present; picking unmeasured)",
                (allt, 100), textcoords="offset points", xytext=(-8, -30), ha="right", fontsize=8, color=INK2)
    ax.set_xscale("log")
    ax.set_ylim(0, 105)
    ax.set_xlabel("prompt tokens per request (o200k count)", color=INK2, fontsize=9)
    ax.set_ylabel("recall@k: gold tool in the shortlist (%)", color=INK2, fontsize=9)
    ax.set_title(f"Held-out requests (n={rows[0]['n']}): shortlist size vs chance the right tool is in it",
                 color=INK, fontsize=10, loc="left")
    ax.grid(True, which="major", color=GRID, lw=0.8)
    ax.tick_params(colors=INK2, labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.legend(fontsize=7.5, frameon=False, loc="center left", bbox_to_anchor=(1.0, 0.5),
              title="dashed = raw, solid = + glossary", title_fontsize=7.5, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def external(r: dict, held: list, chosen: str, results_dir: Path) -> list:
    """Stack Overflow sections: the P8b check, the P8c fixes (tuned on one draw, measured on a fresh one), embeddings."""
    by = {(s["strategy"], s["split"]): s for s in r["strategies"]}
    emb_path = results_dir / "embedding.json"
    emb = json.loads(emb_path.read_text(encoding="utf-8")) if emb_path.exists() else None
    if emb:
        by.update({(s["strategy"], s["split"]): s for s in emb["strategies"]})
    ci = lambda x: f"{pct(x['r@10'])} ({pct(x['r@10_ci95'][0])}-{pct(x['r@10_ci95'][1])})"  # noqa: E731
    mt, mf = r["stackoverflow"]["so_tuning"], r["stackoverflow"]["so_fresh"]
    L = ["## External check: real Stack Overflow titles\n",
         f"Two random draws of titles tagged stripe-payments (fixed seeds, DATASET.md). **Tuning** "
         f"({mt['titles_sampled']} titles, {mt['labels']['op']} scored) was the P8b check; since P8c it is the set the "
         f"fixes were chosen on. **Fresh** ({mf['titles_sampled']} titles, {mf['labels']['op']} scored) was drawn and "
         f"labelled after the fixes were committed and frozen, and nothing was changed after it was scored. Titles "
         f"that are SDK, frontend or app-code questions ({mt['labels']['drop']} + {mf['labels']['drop']}) or that no "
         f"single operation answers ({mt['labels']['no_single_op']} + {mf['labels']['no_single_op']}) are not scored. "
         f"{mt['uses_an_endpoint_word']}/{mt['labels']['op']} tuning and {mf['uses_an_endpoint_word']}/"
         f"{mf['labels']['op']} fresh titles use a word from their own endpoint's path.\n",
         "| strategy | own held-out R@10 (95% CI) | tuning R@1 | tuning R@10 (95% CI) | tuning R@20 | fresh R@1 | "
         "fresh R@10 (95% CI) | fresh R@20 |", "|---|---|---|---|---|---|---|---|"]
    names = [s["strategy"] for s in held] + ([s["strategy"] for s in emb["strategies"] if s["split"] == "heldout"]
                                             if emb else [])
    for n in names:
        h, t, f = by[(n, "heldout")], by[(n, "so_tuning")], by[(n, "so_fresh")]
        name = f"**{n}**" if n == chosen else n
        L.append(f"| {name} | {ci(h)} | {pct(t['r@1'])} | {ci(t)} | {pct(t['r@20'])} | {pct(f['r@1'])} | {ci(f)} | "
                 f"{pct(f['r@20'])} |")
    L.append("\n### Fixed on tuning, measured on fresh\n")
    L.append("`+fix` = a stemmer that also strips -ing/-ed/-e and splits camelCase, plus an SDK/client-concept alias "
             "layer (`redirectToCheckout`, PaymentSheet, Cashier, ...). Both were chosen by reading the tuning set's "
             "misses. R@10 change from adding them:\n")
    L.append("| strategy | own held-out | tuning (chosen on) | fresh (unseen) |")
    L.append("|---|---|---|---|")
    for n in [x for x in names if x.endswith("+fix")]:
        base = n.removesuffix("+fix")
        d = lambda split: (by[(n, split)]["r@10"] - by[(base, split)]["r@10"]) * 100  # noqa: E731
        L.append(f"| {base} → {n} | {d('heldout'):+.1f} pts | {d('so_tuning'):+.1f} pts | {d('so_fresh'):+.1f} pts |")
    for split, m in (("tuning", mt), ("fresh", mf)):
        w = m["r@10_by_wording"]
        L.append(f"\n{split} R@10 by wording, titles with an endpoint word ({m['uses_an_endpoint_word']}) vs without "
                 f"({m['labels']['op'] - m['uses_an_endpoint_word']}): " + "; ".join(
                     f"{k} {pct(v['uses_endpoint_word'])} vs {pct(v['no_endpoint_word'])}" for k, v in w.items()
                     if not k.startswith("char")) + ".")
    L.append("")
    if emb:
        md, run = emb["model"], emb["run"]
        L.append("### Embedding baseline\n")
        L.append(f"`{md['repo']}` (licence {md['licence']}) at revision `{md['revision'][:7]}`, through "
                 f"{md['runtime']} on CPU, sha256-checked. Cards are embedded as-is (no glossary); queries get bge's "
                 f"retrieval instruction. `embed+bm25_glossary` fuses it with bm25+glossary by reciprocal rank. "
                 f"Model load {md['load_ms'] / 1000:.1f} s; peak RSS {run['peak_rss_mb']} MB; measured on "
                 f"{emb.get('host', 'a GitHub Actions runner')}.\n")
        L.append("| strategy | index build s | p95 ms per request | dev R@10 | held-out R@10 | tuning R@10 | fresh R@10 |")
        L.append("|---|---|---|---|---|---|---|")
        for n in ["bm25+glossary"] + [s["strategy"] for s in emb["strategies"] if s["split"] == "heldout"]:
            g = lambda split: by[(n, split)]  # noqa: E731
            build = f"{g('heldout')['index_build_ms'] / 1000:.1f}" if "index_build_ms" in g("heldout") else "< 0.1"
            L.append(f"| {n} | {build} | {g('heldout')['p95_ms']} | {pct(g('dev')['r@10'])} | "
                     f"{pct(g('heldout')['r@10'])} | {pct(g('so_tuning')['r@10'])} | {pct(g('so_fresh')['r@10'])} |")
        L.append("")
    else:
        L.append("*Embedding baseline: not run yet (`python -m tool_shortlist embed`, needs >= 1.5 GB free RAM).*\n")
    return L


def build(results_dir: Path = RESULTS) -> str:
    r, sel, llm = load(results_dir)
    models = [("small", sel["small"]), ("frontier", sel["frontier"])]
    tok = lambda s, k: s["tokens"][str(k)] if str(k) in s["tokens"] else s["tokens"][k]  # noqa: E731
    held = [s for s in r["strategies"] if s["split"] == "heldout"]
    dev = {s["strategy"]: s for s in r["strategies"] if s["split"] == "dev"}
    chosen = r["chosen_for_llm"]
    allt, full = r["all_tools"]["compact_schema_tokens"], r["all_tools"]["full_spec_schema_tokens"]
    L = []
    L.append("# Results\n")
    L.append(f"Generated by `python -m tool_shortlist report`. Spec: Stripe OpenAPI `{r['spec']['commit'][:7]}`, "
             f"{r['spec']['operations']} operations in {r['spec']['groups']} resource groups. Requests: "
             f"{r['tasks']['total']} ({r['tasks']['dev']} dev, {r['tasks']['heldout']} held-out). Settings were "
             f"chosen on dev; the tables below are held-out unless they say otherwise.\n")
    L.append("## Retrieval (measured, CPU only, no API key)\n")
    L.append(f"$ columns are **estimates**: prompt tokens at k=10 (o200k count) plus {OUT_TOKENS_EST} output tokens, "
             f"at the picker's prices ({sel['small']['id']} ${sel['small']['usd_per_m_in']}/${sel['small']['usd_per_m_out']} "
             f"and {sel['frontier']['id']} ${sel['frontier']['usd_per_m_in']}/${sel['frontier']['usd_per_m_out']} per 1M). "
             f"Other tokenisers count differently.\n")
    L.append("| strategy | R@1 | R@5 | R@10 | R@20 | tokens @10 | p95 ms | est. $/1K small @10 | est. $/1K frontier @10 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for s in held:
        name = f"**{s['strategy']}**" if s["strategy"] == chosen else s["strategy"]
        cost = [usd_per_1k(tok(s, 10), m["usd_per_m_in"], m["usd_per_m_out"]) for _, m in models]
        L.append(f"| {name} | {pct(s['r@1'])} | {pct(s['r@5'])} | {pct(s['r@10'])} | {pct(s['r@20'])} | "
                 f"{tok(s, 10):,.0f} | {s['p95_ms']} | {money(cost[0])} | {money(cost[1])} |")
    cost = [usd_per_1k(allt, m["usd_per_m_in"], m["usd_per_m_out"]) for _, m in models]
    L.append(f"| all {r['spec']['operations']} tools, compact cards | 100% by construction | | | | {allt:,} | 0 | "
             f"{money(cost[0])} | {money(cost[1])} |")
    L.append(f"\nBold = the strategy dev chose for the LLM tier (best dev R@10). Sending the spec's own schemas instead of "
             f"compact cards would be at least {full:,} tokens per request ($refs not even expanded).\n")
    L.append("![recall vs prompt tokens](recall_vs_tokens.png)\n")

    L += external(r, held, chosen, results_dir)

    L.append("## LLM tier: pick one tool from the shortlist\n")
    L.append("A model gets the request and the top-k tools and must call one. *In shortlist* caps what any model can "
             "score. Rows marked *not run* show only that ceiling: they need `OPENROUTER_API_KEY` and "
             "`python -m tool_shortlist llm --picked`.\n")
    L.append("| model | k | in shortlist | picked right | right when offered | args right | measured $/1K | p95 ms |")
    L.append("|---|---|---|---|---|---|---|---|")
    ceil = next(s for s in held if s["strategy"] == chosen)
    for role, m in models:
        d = llm.get((m["id"], 10, "heldout"))
        if d and d.get("n"):
            note = "" if d.get("complete") else f" ({d['n']}/{d['total']} run)"
            L.append(f"| {m['id']} ({role}){note} | 10 | {pct(d['in_shortlist'])} | {pct(d['tool_accuracy'])} | "
                     f"{pct(d['accuracy_when_offered'])} | {pct(d['args_ok'])} of {d['args_checked']} | "
                     f"{money(d['usd_per_1k'])} | {d['p95_latency_ms']} |")
        else:
            L.append(f"| {m['id']} ({role}) | 10 | {pct(ceil['r@10'])} | not run (ceiling {pct(ceil['r@10'])}) "
                     f"| not run | not run | not run | not run |")
    L.append("")

    L.append("## Where it breaks (held-out, R@10)\n")
    L.append("| slice | n | " + " | ".join(s["strategy"] for s in held) + " |")
    L.append("|---|---|" + "---|" * len(held))
    for key, label in (("ambiguous", "ambiguous (several right answers)"), ("no_id", "no object id in the request"),
                       ("with_id", "has an object id (cus_..., pi_...)"),
                       ("multi_step_main", "multi-step: main step"),
                       ("multi_step_all_steps", "multi-step: every step in the top 10")):
        n = held[0]["slices"][key]["n"]
        L.append(f"| {label} | {n} | " + " | ".join(pct(s["slices"][key]["r@10"]) for s in held) + " |")
    L.append("")

    L.append("## The circular control\n")
    c = r["circular_control"]
    L.append(f"The same retrievers, queried with each operation's own summary (\"Create a refund\"): the score a "
             f"benchmark gets when its requests reuse the API's words. {c['bm25']['n']} distinct summaries.\n")
    L.append("| retriever | R@1 | R@10 |")
    L.append("|---|---|---|")
    for name, m in c.items():
        L.append(f"| {name} | {pct(m['r@1'])} | {pct(m['r@10'])} |")
    L.append("")

    L.append("## Dev tuning (dev split only)\n")
    L.append("Which card fields to index (R@10 on dev):\n")
    L.append("| fields | bm25 | char |")
    L.append("|---|---|---|")
    from .retrieve import FIELDS
    for f in FIELDS:
        L.append(f"| {f} | {pct(r['tuning']['fields'][f'bm25:{f}']['r@10'])} | "
                 f"{pct(r['tuning']['fields'][f'char:{f}']['r@10'])} |")
    L.append("\nHow many resource groups the router keeps (R@10 on dev): " + ", ".join(
        f"{g} -> {pct(v['r@10'])}" for g, v in r["tuning"]["router_groups"].items()) + ".\n")
    L.append("Dev R@10 by strategy: " + ", ".join(f"{n} {pct(s['r@10'])}" for n, s in dev.items()) + ".\n")

    run = r["run"]
    L.append("## Run\n")
    L.append(f"Whole retrieval eval: {run['seconds']} s on a laptop CPU ({run['machine']}, Python {run['python']}). "
             f"Peak process memory {run['peak_rss_mb']} MB; lowest free RAM seen {run['min_free_gb']} GB "
             f"(the run aborts below {run['floor_gb']} GB free or above {run['ceiling_mb']:.0f} MB). "
             f"Tokens: {run['tokenizer']}.\n")
    text = "\n".join(L)
    (results_dir / "RESULTS.md").write_text(text, encoding="utf-8")
    plot(r, results_dir / "recall_vs_tokens.png")
    return text


__all__ = ["build", "plot", "slug"]
