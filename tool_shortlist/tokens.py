"""Prompt-size accounting. Counts use tiktoken's o200k_base encoding (OpenAI's current family); Llama and Gemini
tokenisers count differently, so every $ figure built on these is labelled an estimate."""
import json
from functools import lru_cache

import tiktoken

SYSTEM = ("You operate a Stripe account for the user. Call exactly one of the provided tools: the API operation that "
          "carries out the request. If the request needs several steps, call the one that makes the main change. "
          "Fill in every argument the request gives you.")
OUT_TOKENS_EST = 60  # one tool call with a few arguments


@lru_cache(maxsize=1)
def _enc():
    return tiktoken.get_encoding("o200k_base")


def count(text: str) -> int:
    return len(_enc().encode(text))


def tools_tokens(schemas: list) -> int:
    return count(json.dumps(schemas, separators=(",", ":")))


def prompt_tokens(request: str, schemas: list) -> int:
    """System + user message + tool definitions, plus a small allowance for chat formatting."""
    return count(SYSTEM) + count(request) + tools_tokens(schemas) + 12


def usd_per_1k(in_tokens: float, usd_in: float, usd_out: float, out_tokens: float = OUT_TOKENS_EST) -> float:
    """Prices are $ per 1M tokens; returns $ per 1,000 requests."""
    return (in_tokens * usd_in + out_tokens * usd_out) / 1e6 * 1000
