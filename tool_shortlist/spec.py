"""Stripe's public OpenAPI spec (MIT, github.com/stripe/openapi), pinned to one commit and hash-checked.

Every operation becomes a tool card: name (operationId), method, path, summary, description and its parameters
(path, query and top-level form-body fields). Nested body objects stay one level deep on purpose: a tool card is
what the model sees, and the full nested schema is what makes "just send all the tools" so expensive.
"""
import hashlib
import html
import json
import os
import re
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

COMMIT = "2d76dce1561f7c1ac259808bd27ae851ae4dbc6d"
URL = f"https://raw.githubusercontent.com/stripe/openapi/{COMMIT}/openapi/spec3.json"
SHA256 = "7cff4cc46d0654101a36a3302f7544640f5f73e4f3cad6f264f0e23c19fa1776"
METHODS = ("get", "post", "delete")
MAX_TOOL_NAME = 64  # OpenAI-style function names: ^[a-zA-Z0-9_-]{1,64}$


def data_dir() -> Path:
    return Path(os.environ.get("TOOL_SHORTLIST_DATA", Path(__file__).resolve().parent.parent / "data"))


def fetch() -> Path:
    path = data_dir() / "spec3.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL, timeout=120) as r:
            path.write_bytes(r.read())
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != SHA256:
        raise SystemExit(f"{path}: sha256 {got} != pinned {SHA256}; delete it and fetch again")
    return path


@dataclass
class Param:
    name: str
    where: str  # path | query | body
    required: bool
    type: str
    description: str


@dataclass
class Card:
    name: str
    method: str
    path: str
    summary: str
    description: str
    params: list = field(default_factory=list)

    @property
    def group(self) -> str:
        """The resource group: first path segment after /v1 ('/v1/payment_intents/{intent}' -> 'payment_intents')."""
        return self.path.split("/")[2]

    @property
    def required(self) -> set:
        return {p.name for p in self.params if p.required}


def clean(text: str) -> str:
    """Spec descriptions are HTML/markdown: keep the words, drop tags and link targets."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _type(schema: dict) -> str:
    if "type" in schema:
        return schema["type"]
    for k in ("anyOf", "oneOf"):
        if k in schema:
            types = [s.get("type", "object") for s in schema[k] if s.get("enum") != [""]]
            return types[0] if types else "string"
    return "object"


def cards(spec: dict) -> list:
    out = []
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in METHODS:
                continue
            params = [Param(p["name"], p["in"], bool(p.get("required")), _type(p.get("schema", {})),
                            clean(p.get("description", ""))) for p in op.get("parameters", [])
                      if p["in"] in ("path", "query") and p["name"] != "expand"]
            body = op.get("requestBody", {}).get("content", {}).get("application/x-www-form-urlencoded", {})
            schema = body.get("schema", {})
            req = set(schema.get("required", []))
            for name, s in schema.get("properties", {}).items():
                if name == "expand":
                    continue
                params.append(Param(name, "body", name in req, _type(s), clean(s.get("description", ""))))
            out.append(Card(op["operationId"], method.upper(), path, op.get("summary", "").strip(),
                            clean(op.get("description", "")), params))
    return out


def load(path=None) -> list:
    path = Path(path) if path else fetch()
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    return cards(spec)


def full_schema_chars(path=None) -> dict:
    """Size of each operation exactly as the spec defines it (nested body schemas included, $refs unresolved)."""
    with open(Path(path) if path else fetch(), encoding="utf-8") as f:
        spec = json.load(f)
    out = {}
    for p, item in spec["paths"].items():
        for method, op in item.items():
            if method in METHODS:
                body = op.get("requestBody", {}).get("content", {}).get("application/x-www-form-urlencoded", {})
                out[op["operationId"]] = json.dumps({"name": op["operationId"], "description": op.get("description", ""),
                                                     "parameters": op.get("parameters", []),
                                                     "body": body.get("schema", {})}, separators=(",", ":"))
    return out


def tool_name(op_id: str) -> str:
    """Some operationIds are longer than the 64 characters a function name may have: shorten them, stably."""
    if len(op_id) <= MAX_TOOL_NAME:
        return op_id
    return op_id[:MAX_TOOL_NAME - 9] + "_" + hashlib.sha1(op_id.encode()).hexdigest()[:8]


def tool_schema(card: Card, desc_chars: int = 300, param_chars: int = 80) -> dict:
    """The compact tool definition the model is shown (OpenAI tools format)."""
    desc = card.summary or card.name
    if card.description and card.description != card.summary:
        desc += ". " + card.description[:desc_chars]
    props = {}
    for p in card.params:
        props[p.name] = {"type": p.type if p.type in ("string", "integer", "boolean", "number", "array", "object")
                         else "string"}
        if p.description:
            props[p.name]["description"] = p.description[:param_chars]
        if props[p.name]["type"] == "array":
            props[p.name]["items"] = {"type": "string"}
    return {"type": "function", "function": {
        "name": tool_name(card.name), "description": desc,
        "parameters": {"type": "object", "properties": props, "required": sorted(card.required)}}}
