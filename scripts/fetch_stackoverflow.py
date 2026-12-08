"""Sample Stack Overflow question titles tagged stripe-payments: an external test set nobody on this project wrote.

Sampling (fixed seed; reproducible as long as old questions aren't deleted). Anonymous calls can't page past 25, so:
count the tag's questions per calendar year (2011-2025, one call each), draw 16 years in proportion to those counts,
pick a random moment in each drawn year, take the first 20 questions created from that moment, keep 5 at random.
That is close to uniform over questions, clustered in 16 bursts. 80 titles in about 31 calls (quota: 300 a day).
Only titles, ids, links, dates and tags are kept.

Titles are user content under CC BY-SA (2.5 before 2011-04-08, 3.0 before 2018-05-02, 4.0 after); each row keeps its
link and licence. Writes tasks/stackoverflow_raw.jsonl; labels live in tasks/stackoverflow_labels.json (see DATASET.md).

Two batches were drawn: seed 20261208 (so001-so080) and, because only about a quarter of the first batch asks
about an API operation, seed 20261209 (so081-so160), appended before any strategy was run on either. These 160 became
the "tuning" set in P8c. The fresh set (P8c, after the fixes were frozen):
  python scripts/fetch_stackoverflow.py 20261210 --draws 30 --prefix fr --out tasks/stackoverflow_fresh_raw.jsonl       --exclude tasks/stackoverflow_raw.jsonl
"""
import gzip
import html
import json
import random
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.stackexchange.com/2.3/questions"
SEED, YEARS, DRAWS, PER_DRAW = 20261208, range(2011, 2026), 16, 5
OUT = Path(__file__).resolve().parent.parent / "tasks" / "stackoverflow_raw.jsonl"


def licence(ts: int) -> str:
    d = datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
    return "CC BY-SA 2.5" if d < "2011-04-08" else "CC BY-SA 3.0" if d < "2018-05-02" else "CC BY-SA 4.0"


def call(params: str) -> dict:
    url = f"{API}?{params}&tagged=stripe-payments&site=stackoverflow"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Encoding": "gzip"}), timeout=30) as r:
        raw = r.read()
    d = json.loads(gzip.decompress(raw) if raw[:2] == bytes([0x1F, 0x8B]) else raw)
    time.sleep(max(d.get("backoff", 0), 0.4))
    return d


def ts(year: int) -> int:
    return int(datetime(year, 1, 1, tzinfo=timezone.utc).timestamp())


def main(seed: int = SEED, append: bool = False, out: Path = OUT, draws: int = DRAWS, exclude=(), prefix="so"):
    rng = random.Random(seed)
    old = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()] if append and out.exists() else []
    excluded = {json.loads(x)["so_id"] for f in exclude for x in Path(f).read_text(encoding="utf-8").splitlines()}
    counts = {y: call(f"fromdate={ts(y)}&todate={ts(y + 1) - 1}&filter=total")["total"] for y in YEARS}
    print("questions per year:", counts)
    rows, seen = [], {r["so_id"] for r in old} | excluded
    for y in sorted(rng.choices(list(counts), weights=list(counts.values()), k=draws)):
        start = rng.randrange(ts(y), ts(y + 1))
        d = call(f"pagesize=20&order=asc&sort=creation&fromdate={start}")
        items = [q for q in sorted(d["items"], key=lambda q: q["question_id"]) if q["question_id"] not in seen]
        for q in rng.sample(items, min(PER_DRAW, len(items))):
            seen.add(q["question_id"])
            rows.append({"so_id": q["question_id"], "link": f"https://stackoverflow.com/q/{q['question_id']}",
                         "title": html.unescape(q["title"]),
                         "created": datetime.fromtimestamp(q["creation_date"], timezone.utc).date().isoformat(),
                         "licence": licence(q["creation_date"]), "tags": q.get("tags", [])})
        print(f"draw in {y}: quota left {d.get('quota_remaining')}")
    rows = [{"id": f"{prefix}{len(old) + i:03d}", **r} for i, r in enumerate(rows, 1)]
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in old + rows), encoding="utf-8")
    print(len(rows), "new titles,", len(old) + len(rows), "in all ->", out)


if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("seed", type=int, nargs="?", default=SEED)
    a.add_argument("--append", action="store_true")
    a.add_argument("--out", type=Path, default=OUT)
    a.add_argument("--draws", type=int, default=DRAWS)
    a.add_argument("--exclude", nargs="*", default=[])
    a.add_argument("--prefix", default="so")
    x = a.parse_args()
    main(x.seed, x.append, x.out, x.draws, x.exclude, x.prefix)
