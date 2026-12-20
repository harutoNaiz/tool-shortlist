"""LLM choice experiment: given a candidate list, does a small local model pick the right operation?

Protocol: docs/PROTOCOL_LLM_CHOICE.md (written before the run). The model sees the request and a compact list of
candidates (operationId, method, path, summary, first 120 characters of the description) and must answer with one
JSON object {"operation": "<operationId>"}. The answer is parsed deterministically: the first JSON object in the
reply that has a string "operation" key. It counts as chosen only if that string equals an offered operationId
exactly; anything else is invalid (no JSON, or an id that wasn't offered). No repair, no fuzzy matching.
"""
import hashlib
import json
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from . import retrieve, spec, tasks as tasks_mod
from .evaluate import RESULTS, wilson
from .guard import Guard

OUT_DIR = RESULTS / "llm_choice"
SETS = ("heldout", "so_tuning", "so_fresh")
# arm -> (strategy name or None for the oracle arm, k)
ARMS = {"glossary10": ("bm25+glossary", 10), "bm25_10": ("bm25", 10),
        "random10_with_gold": (None, 10), "glossary30": ("bm25+glossary", 30)}
FIELDS = "summary+path+desc+params"
SYSTEM = ("You choose which Stripe API operation carries out a user's request. You are given a list of candidate "
          "operations. Answer with exactly one JSON object and nothing else: {\"operation\": \"<operationId>\"}, "
          "where the value is copied exactly from the list.")


def load_set(name: str) -> list:
    if name == "heldout":
        return [t for t in tasks_mod.load() if t["split"] == "heldout"]
    raw, labels = tasks_mod.EXTERNAL[name]
    return tasks_mod.load_stackoverflow(raw, labels, split=name)


def random_with_gold(task: dict, names: list, k: int) -> list:
    """k operation names: one acceptable operation plus k-1 others, seeded by the task id, shuffled."""
    rng = random.Random(hashlib.sha256(task["id"].encode()).hexdigest())
    gold = sorted(task["gold"])
    others = sorted(set(names) - set(gold))
    out = [rng.choice(gold)] + rng.sample(others, k - 1)
    rng.shuffle(out)
    return out


def candidates(arm: str, task: dict, cards: list, strategies: dict) -> list:
    """The offered operation names, in the order the model sees them."""
    strat, k = ARMS[arm]
    names = [c.name for c in cards]
    if strat is None:
        return random_with_gold(task, names, k)
    return [names[i] for i in strategies[strat].rank(task["text"])[:k]]


def build_strategies(cards: list) -> dict:
    return {n: retrieve.build(n, cards, FIELDS) for n in {s for s, _ in ARMS.values() if s}}


def render(card) -> str:
    line = f"- {card.name}: {card.method.upper()} {card.path} - {card.summary or card.name}"
    if card.description and card.description != card.summary:
        line += ". " + card.description[:120].replace("\n", " ")
    return line


def messages(task: dict, offered: list, by_name: dict) -> list:
    body = "Request: " + task["text"] + "\n\nCandidate operations:\n" + "\n".join(render(by_name[n]) for n in offered)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": body}]


def parse_choice(text: str, offered: list) -> tuple:
    """(operation, status). status: ok | not_offered | no_json. Deterministic: first JSON object with a string
    'operation' key; exact string match against the offered ids."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text or ""):
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("operation"), str):
            op = obj["operation"].strip()
            return (op, "ok") if op in offered else (op, "not_offered")
    return None, "no_json"


class Ollama:
    """OpenAI-compatible chat endpoint, temperature 0, fixed seed. Reply: (text, prompt_tokens, completion_tokens)."""

    def __init__(self, model: str, base_url: str, timeout: float = 600):
        self.model, self.url, self.timeout = model, base_url.rstrip("/") + "/chat/completions", timeout

    def call(self, msgs: list) -> tuple:
        body = json.dumps({"model": self.model, "messages": msgs, "temperature": 0, "seed": 0,
                           "max_tokens": 80}).encode()
        for attempt in range(4):
            try:
                req = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    d = json.loads(r.read())
                break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        u = d.get("usage") or {}
        return (d["choices"][0]["message"].get("content") or "", int(u.get("prompt_tokens", 0)),
                int(u.get("completion_tokens", 0)))


class Scripted:
    """For tests: answer(user_message, offered_names) -> reply text."""

    def __init__(self, answer):
        self.answer = answer

    def call(self, msgs: list) -> tuple:
        offered = re.findall(r"^- (\S+?):", msgs[-1]["content"], re.M)
        return self.answer(msgs[-1]["content"], offered), len(msgs[-1]["content"]) // 4, 10


def run_one(client, arm: str, set_name: str, task: dict, cards: list, by_name: dict, strategies: dict) -> dict:
    offered = candidates(arm, task, cards, strategies)
    msgs = messages(task, offered, by_name)
    start = time.perf_counter()
    text, p_tok, c_tok = client.call(msgs)
    ms = round((time.perf_counter() - start) * 1000, 1)
    op, status = parse_choice(text, offered)
    return {"id": task["id"], "set": set_name, "arm": arm, "n_offered": len(offered),
            "in_candidates": any(g in offered for g in task["gold"]), "picked": op, "status": status,
            "correct": status == "ok" and op in task["gold"], "prompt_tokens": p_tok, "completion_tokens": c_tok,
            "latency_ms": ms, "reply": (text or "")[:160]}


def out_path(arm: str, set_name: str, model_slug: str, out_dir: Path = OUT_DIR) -> Path:
    return out_dir / f"{arm}__{set_name}__{model_slug}.jsonl"


def run(client, model: str, arm: str, set_name: str, shard: str = "1/1", max_calls: int = 10**9,
        out_dir: Path = OUT_DIR, spec_path=None) -> dict:
    guard = Guard()
    k_, n_ = (int(x) for x in shard.split("/"))
    cards = spec.load(spec_path)
    by_name = {c.name: c for c in cards}
    strategies = build_strategies(cards)
    rows = [t for i, t in enumerate(load_set(set_name)) if i % n_ == k_ - 1]
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")
    path = out_path(arm, set_name, slug, out_dir)
    if n_ > 1:
        path = path.with_name(path.stem + f"__shard{k_}of{n_}.jsonl")
    done = {}
    if path.exists():
        done = {d["id"]: d for d in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if d}
    calls = 0
    with open(path, "a", encoding="utf-8") as f:
        for i, t in enumerate(rows):
            if t["id"] in done or calls >= max_calls:
                continue
            if i % 10 == 0:
                guard.check(f"choice {arm}/{set_name} request {i}")
            row = run_one(client, arm, set_name, t, cards, by_name, strategies)
            done[t["id"]] = row
            f.write(json.dumps(row) + "\n")
            f.flush()
            calls += 1
    return {"file": str(path), "n": len(done), "of": len(rows)}


def summarise(rows: list) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0}
    right = sum(r["correct"] for r in rows)
    present = [r for r in rows if r["in_candidates"]]
    lat = np.array([r["latency_ms"] for r in rows])
    lo, hi = wilson(right / n, n)
    return {"n": n, "right": round(right / n, 4), "right_ci95": (lo, hi),
            "gold_present": round(len(present) / n, 4),
            "right_given_present": round(sum(r["correct"] for r in present) / len(present), 4) if present else None,
            "no_json": sum(r["status"] == "no_json" for r in rows),
            "not_offered": sum(r["status"] == "not_offered" for r in rows),
            "mean_prompt_tokens": round(float(np.mean([r["prompt_tokens"] for r in rows])), 1),
            "p50_ms": round(float(np.percentile(lat, 50))), "p95_ms": round(float(np.percentile(lat, 95)))}


def load_rows(out_dir: Path = OUT_DIR) -> list:
    rows = []
    for p in sorted(out_dir.glob("*.jsonl")):
        rows += [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows


LABEL = {"glossary10": "bm25+glossary, top 10", "bm25_10": "plain bm25, top 10",
         "random10_with_gold": "random 10 incl. the right one (ceiling)", "glossary30": "bm25+glossary, top 30"}
SET_LABEL = {"heldout": "our requests, held-out", "so_tuning": "Stack Overflow draw 1", "so_fresh": "Stack Overflow draw 2"}


def report_md(rows: list) -> str:
    out = ["# LLM choice: does the model pick the right operation from the shortlist?", "",
           "Generated by `python -m tool_shortlist choice-report` from the raw rows in `results/llm_choice/`. "
           "Protocol and predictions (written before the run): [docs/PROTOCOL_LLM_CHOICE.md](../docs/PROTOCOL_LLM_CHOICE.md).", ""]
    for s in SETS:
        sub = [r for r in rows if r["set"] == s]
        if not sub:
            continue
        out += [f"## {SET_LABEL[s]}", "",
                "| arm | n | chosen right | 95% interval | right op offered | right, given offered | no JSON | id not offered "
                "| prompt tokens | p50 latency | p95 latency |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            m = summarise([r for r in sub if r["arm"] == arm])
            if not m["n"]:
                continue
            pct = lambda x: "-" if x is None else f"{x * 100:.1f}%"  # noqa: E731
            out.append(f"| {LABEL[arm]} | {m['n']} | **{pct(m['right'])}** | {pct(m['right_ci95'][0])} to "
                       f"{pct(m['right_ci95'][1])} | {pct(m['gold_present'])} | {pct(m['right_given_present'])} | "
                       f"{m['no_json']} | {m['not_offered']} | {m['mean_prompt_tokens']:.0f} | "
                       f"{m['p50_ms'] / 1000:.1f} s | {m['p95_ms'] / 1000:.1f} s |")
        out.append("")
    return "\n".join(out) + "\n"
