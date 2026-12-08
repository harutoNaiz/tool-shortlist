"""The request set (tasks/tasks.jsonl) and the rule that keeps it from being circular.

Rule: a request may not contain any word of its gold operation's URL path (for an ambiguous request, of any
acceptable operation's path). "Contain" is prefix-based after a light stem, so "refunded" breaks a /v1/refunds
task and "invoicing" breaks a /v1/invoices one. Object ids (cus_..., pi_...), e-mails, URLs and domains are
arguments, not phrasing, and are exempt: they are reported as their own slice because some id prefixes do leak
the resource type, exactly as they do in real traffic.
"""
import json
import re
from pathlib import Path

from .text import stem

TASKS = Path(__file__).resolve().parent.parent / "tasks" / "tasks.jsonl"
ID = re.compile(r"\b[A-Za-z]+(?:_[A-Za-z0-9]+)+\b")
EXEMPT = re.compile(r"\S+@\S+|https?://\S+|\b[\w-]+(?:\.[\w-]+)+\b")


def load(path=TASKS) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def path_words(path: str) -> set:
    out = set()
    for seg in path.split("/"):
        if not seg or seg == "v1" or seg.startswith("{"):
            continue
        out |= {stem(w) for w in seg.split("_") if len(w) >= 3}
    return out


def phrasing(text: str) -> str:
    """The request with ids, e-mails, URLs and domains removed."""
    return ID.sub(" ", EXEMPT.sub(" ", text))


def has_id(text: str) -> bool:
    return bool(ID.search(text))


def violations(task: dict, cards_by_name: dict) -> list:
    banned = set().union(*(path_words(cards_by_name[g].path) for g in task["gold"]))
    words = [stem(w) for w in re.findall(r"[a-z0-9]+", phrasing(task["text"]).lower())]
    return sorted({w for w in words if any(w.startswith(b) for b in banned)})


SO_RAW = TASKS.with_name("stackoverflow_raw.jsonl")  # the "tuning" set since P8c
SO_LABELS = TASKS.with_name("stackoverflow_labels.json")
SO_FRESH_RAW = TASKS.with_name("stackoverflow_fresh_raw.jsonl")  # drawn after the P8c fixes were frozen
SO_FRESH_LABELS = TASKS.with_name("stackoverflow_fresh_labels.json")
EXTERNAL = {"so_tuning": (SO_RAW, SO_LABELS), "so_fresh": (SO_FRESH_RAW, SO_FRESH_LABELS)}


def load_stackoverflow(raw=SO_RAW, labels=SO_LABELS, split="so_tuning") -> list:
    """Stack Overflow titles (CC BY-SA, see DATASET.md) that ask for one API operation, as request rows."""
    lab = json.loads(Path(labels).read_text(encoding="utf-8"))
    rows = []
    for line in Path(raw).read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        lb = lab[q["id"]]
        if lb["label"] == "op":
            rows.append({"id": q["id"], "split": split, "text": q["title"], "gold": lb["gold"],
                         "tags": ["ambiguous"] if len(lb["gold"]) > 1 else [], "link": q["link"]})
    return rows
