"""python -m tool_shortlist {fetch,eval,llm,report}

  fetch    download Stripe's spec (pinned commit, sha256 checked) into data/
  eval     retrieval strategies on dev, held-out and the Stack Overflow sets -> results/retrieval.json, misses.md
  embed    the bge-small embedding baseline (needs >= 1.5 GB free RAM) -> results/embedding.json
  llm      the LLM tier on the strategy dev chose; --picked runs both models in results/model_selection.json
  choice   pre-registered LLM choice experiment, local Ollama model (docs/PROTOCOL_LLM_CHOICE.md)
  choice-report  results/LLM_CHOICE.md from results/llm_choice/*.jsonl
  report   results/RESULTS.md and results/recall_vs_tokens.png
"""
import argparse
import json
import sys

from . import choice, evaluate, report, spec, tier


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="tool_shortlist", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch")
    sub.add_parser("eval")
    sub.add_parser("embed")
    sub.add_parser("report")
    c = sub.add_parser("choice")
    c.add_argument("--model", default="qwen3:4b-instruct")
    c.add_argument("--base-url", default="http://localhost:11434/v1")
    c.add_argument("--arm", required=True, choices=list(choice.ARMS))
    c.add_argument("--set", required=True, choices=list(choice.SETS))
    c.add_argument("--shard", default="1/1", help="K/N: every Nth request starting at K")
    c.add_argument("--max-calls", type=int, default=10**9)
    sub.add_parser("choice-report")
    q = sub.add_parser("llm")
    q.add_argument("--picked", action="store_true", help="run the small and frontier models from model_selection.json")
    q.add_argument("--model")
    q.add_argument("--usd-in", type=float, default=0.0, help="$ per 1M prompt tokens")
    q.add_argument("--usd-out", type=float, default=0.0, help="$ per 1M completion tokens")
    q.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    q.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    q.add_argument("--k", type=int, nargs="+", default=[10])
    q.add_argument("--split", default="heldout", choices=["heldout", "dev", "all"])
    q.add_argument("--max-calls", type=int, default=1000)
    q.add_argument("--tool-choice", default="required", help="'required', or 'auto' for providers without it")
    a = p.parse_args(argv)

    if a.cmd == "fetch":
        print(spec.fetch())
    elif a.cmd == "eval":
        r = evaluate.run()
        for s in r["strategies"]:
            print(f"{s['strategy']:22} {s['split']:8} R@1 {s['r@1']:.3f} R@10 {s['r@10']:.3f} "
                  f"R@20 {s['r@20']:.3f} tokens@10 {s['tokens'][10]:.0f} p95 {s['p95_ms']} ms")
        print("chosen for the LLM tier:", r["chosen_for_llm"], "| run:", r["run"])
    elif a.cmd == "embed":
        r = evaluate.run_embed()
        for s in r["strategies"]:
            print(f"{s['strategy']:22} {s['split']:9} R@1 {s['r@1']:.3f} R@10 {s['r@10']:.3f} R@20 {s['r@20']:.3f} "
                  f"p95 {s['p95_ms']} ms build {s['index_build_ms']} ms")
        print("run:", r["run"], "model load ms:", r["model"]["load_ms"])
    elif a.cmd == "llm":
        if a.picked:
            sel = json.loads((evaluate.RESULTS / "model_selection.json").read_text(encoding="utf-8"))
            runs = [(m["id"], m["usd_per_m_in"], m["usd_per_m_out"]) for m in (sel["small"], sel["frontier"])]
        elif a.model:
            runs = [(a.model, a.usd_in, a.usd_out)]
        else:
            p.error("llm needs --picked or --model")
        for model, usd_in, usd_out in runs:
            client = tier.llm.OpenAICompatible(model, a.base_url, a.api_key_env, tool_choice=a.tool_choice)
            for k in a.k:
                s = tier.run(client, model, usd_in, usd_out, k=k, split=a.split, max_calls=a.max_calls)
                print(json.dumps(s))
        report.build()
    elif a.cmd == "choice":
        print(json.dumps(choice.run(choice.Ollama(a.model, a.base_url), a.model, a.arm, a.set, a.shard, a.max_calls)))
    elif a.cmd == "choice-report":
        path = evaluate.RESULTS / "LLM_CHOICE.md"
        path.write_text(choice.report_md(choice.load_rows()), encoding="utf-8")
        print(path)
    elif a.cmd == "report":
        print(report.build())


if __name__ == "__main__":
    main()
