"""The LLM tier: the model sees the request and only the shortlisted tools, and must call one.

Scored on two things: did it call an acceptable operation, and (for requests that carry them) did it fill the
required arguments with the values the request gave. A reply with no tool call, or a tool that wasn't offered,
counts as wrong. Any OpenAI-compatible endpoint works (OpenRouter by default); the key is read from the
environment variable you name and never written anywhere.
"""
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import spec, tokens


@dataclass
class Reply:
    tool: str = ""
    args: dict = field(default_factory=dict)
    text: str = ""
    in_tokens: int = 0
    out_tokens: int = 0


class OpenAICompatible:
    def __init__(self, model: str, base_url: str, api_key_env: str, timeout: float = 90, tool_choice="required"):
        key = os.environ.get(api_key_env)
        if not key:
            raise SystemExit(f"set {api_key_env} in your environment first")
        self.model, self.url, self.timeout, self.tool_choice = model, base_url.rstrip("/") + "/chat/completions", timeout, tool_choice
        self._headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    def call(self, messages: list, tools: list) -> Reply:
        body = json.dumps({"model": self.model, "messages": messages, "tools": tools, "tool_choice": self.tool_choice,
                           "temperature": 0, "max_tokens": 400}).encode()
        for attempt in range(4):
            try:
                req = urllib.request.Request(self.url, body, self._headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    d = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503) or attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        msg = d["choices"][0]["message"]
        u = d.get("usage") or {}
        reply = Reply(text=(msg.get("content") or "")[:200], in_tokens=int(u.get("prompt_tokens", 0)),
                      out_tokens=int(u.get("completion_tokens", 0)))
        calls = msg.get("tool_calls") or []
        if calls:
            fn = calls[0].get("function", {})
            reply.tool = fn.get("name", "")
            try:
                reply.args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                reply.args = {"_unparsed": fn.get("arguments")}
        return reply


class Scripted:
    """For tests: answer(request, offered_tool_names) -> (tool_name, args)."""

    def __init__(self, answer):
        self.answer = answer

    def call(self, messages: list, tools: list) -> Reply:
        name, args = self.answer(messages[-1]["content"], [t["function"]["name"] for t in tools])
        return Reply(tool=name, args=args, in_tokens=tokens.count(json.dumps(tools)) + 100, out_tokens=20)


def _norm(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip().lower()
        try:
            return float(s)
        except ValueError:
            return s
    if isinstance(v, list):
        return sorted(str(_norm(x)) for x in v)
    return v


def args_match(expected: dict, got: dict) -> bool:
    """Every required argument present with the request's value (extra optional arguments are fine)."""
    return all(k in got and _norm(got[k]) == _norm(v) for k, v in expected.items())


def select(client, task: dict, shortlist: list, usd_in: float = 0.0, usd_out: float = 0.0) -> dict:
    """shortlist: Cards in rank order. Returns the scored outcome for one request."""
    schemas = [spec.tool_schema(c) for c in shortlist]
    back = {spec.tool_name(c.name): c.name for c in shortlist}
    messages = [{"role": "system", "content": tokens.SYSTEM}, {"role": "user", "content": task["text"]}]
    start = time.perf_counter()
    r = client.call(messages, schemas)
    picked = back.get(r.tool)
    correct = picked in task["gold"]
    out = {"id": task["id"], "picked": picked or r.tool or None, "offered": picked is not None,
           "no_call": not r.tool, "correct": correct,
           "in_shortlist": any(c.name in task["gold"] for c in shortlist),
           "args_checked": "args" in task and correct,
           "args_ok": args_match(task["args"], r.args) if "args" in task and correct else None,
           "in_tokens": r.in_tokens, "out_tokens": r.out_tokens,
           "usd": (r.in_tokens * usd_in + r.out_tokens * usd_out) / 1e6,
           "latency_ms": round((time.perf_counter() - start) * 1000, 1), "text": r.text}
    return out
