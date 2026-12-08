"""Embedding baseline: BAAI/bge-small-en-v1.5 (MIT licence, ~130 MB) run through onnxruntime. No torch.

Model files come from the official BAAI repo on Hugging Face at a pinned revision and are sha256-checked. It's a
model load, so it starts only with >= 1.5 GB of free RAM and aborts below 1.0 GB, checked during the run too.
Queries get bge's recommended retrieval instruction; cards don't. CLS pooling, L2-normalised, cosine similarity.
"""
import hashlib
import shutil
import time
import urllib.request

import numpy as np
import psutil

from . import retrieve, spec
from .guard import Guard, ResourceError

REPO = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
SHA = {"onnx/model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",  # 133,093,490 bytes
       "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
START_FREE_GB, FLOOR_GB, MAX_RSS_MB = 1.5, 1.0, 1200


def model_dir():
    return spec.data_dir() / "bge-small-en-v1.5"


def fetch() -> dict:
    out = {}
    for name in SHA:
        path = model_dir() / name.replace("/", "_")
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
            with urllib.request.urlopen(url, timeout=300) as r, open(path, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if SHA.get(name) and got != SHA[name]:
            raise SystemExit(f"{path}: sha256 {got} != pinned {SHA[name]}")
        out[name] = (path, got)
    return out


class Embedder:
    def __init__(self, threads: int = 2):
        free = psutil.virtual_memory().available / 2**30
        if free < START_FREE_GB:
            raise ResourceError(f"embedding run needs >= {START_FREE_GB} GB free to start; {free:.2f} GB free now")
        import onnxruntime as ort
        from tokenizers import Tokenizer
        files = fetch()
        self.tok = Tokenizer.from_file(str(files["tokenizer.json"][0]))
        self.tok.enable_truncation(max_length=256)
        self.tok.enable_padding(pad_id=0, pad_token="[PAD]")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        self.sess = ort.InferenceSession(str(files["onnx/model.onnx"][0]), opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}

    def encode(self, texts: list, batch: int = 16, guard: Guard = None) -> np.ndarray:
        out = []
        for i in range(0, len(texts), batch):
            if guard:
                guard.check(f"embedding batch {i // batch}")
            enc = self.tok.encode_batch(texts[i:i + batch])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            cls = self.sess.run(None, feed)[0][:, 0, :]
            out.append(cls / np.linalg.norm(cls, axis=1, keepdims=True))
        return np.vstack(out)


class EmbedStrategy(retrieve.Strategy):
    name = "embed"

    def __init__(self, embedder: Embedder, docs: list, guard: Guard = None):
        self.e = embedder
        t = time.perf_counter()
        self.matrix = embedder.encode(docs, guard=guard)
        self.build_ms = (time.perf_counter() - t) * 1000

    def rank(self, text):
        q = self.e.encode([QUERY_PREFIX + text])[0]
        return np.argsort(-(self.matrix @ q), kind="stable").tolist()


def strategies(cards, embedder: Embedder, guard: Guard, fields="summary+path+desc+params") -> list:
    """embed alone, and embed fused (RRF) with bm25+glossary, the best lexical strategy on held-out."""
    docs = [retrieve.card_text(c, retrieve.FIELDS[fields]) for c in cards]
    e = EmbedStrategy(embedder, docs, guard)
    fused = retrieve.Hybrid(e, retrieve.build("bm25+glossary", cards, fields))
    fused.name = "embed+bm25_glossary"
    return [e, fused]
