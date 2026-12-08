"""Shortlisting strategies. Each one ranks all operations for a request; the top k become the model's tools.

  bm25         Okapi BM25 over the tool cards (implemented here: ~30 lines over a sparse matrix)
  char         TF-IDF over character 3-5 grams, cosine similarity (catches 'refunded' vs 'refund', typos)
  router_bm25  two-stage: BM25 picks the top-G resource groups (payment_intents, invoices, ...), then BM25 ranks
               the operations inside them; everything else follows, so the ranking stays complete
  hybrid       reciprocal-rank fusion of bm25 and char
  +glossary    the same, with the payments glossary (glossary.py) added to cards and id prefixes to requests
"""
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer

from . import glossary, sdk_aliases
from .text import camel_words, tokens, tokens_v2

FIELDS = {
    "summary": ("summary",),
    "summary+path": ("summary", "path"),
    "summary+path+desc": ("summary", "path", "description"),
    "summary+path+desc+params": ("summary", "path", "description", "params"),
}


def card_text(card, fields=FIELDS["summary+path+desc+params"]) -> str:
    parts = []
    if "summary" in fields:
        parts.append(card.summary or camel_words(card.name))
    if "path" in fields:
        parts.append(" ".join(s.replace("_", " ") for s in card.path.split("/")[2:] if not s.startswith("{")))
    if "description" in fields:
        parts.append(card.description)
    if "params" in fields:
        parts.append(" ".join(p.name.replace("_", " ") for p in card.params))
    return " ".join(parts)


class BM25:
    def __init__(self, docs: list, k1: float = 1.2, b: float = 0.75):
        self.vocab = {}
        rows, cols, vals = [], [], []
        lengths = []
        for i, doc in enumerate(docs):
            counts = {}
            for t in doc:
                j = self.vocab.setdefault(t, len(self.vocab))
                counts[j] = counts.get(j, 0) + 1
            for j, c in counts.items():
                rows.append(i), cols.append(j), vals.append(c)
            lengths.append(len(doc))
        tf = sparse.csr_matrix((vals, (rows, cols)), shape=(len(docs), len(self.vocab)), dtype=np.float64)
        n, dl = len(docs), np.asarray(lengths, dtype=np.float64)
        df = np.bincount(tf.indices, minlength=len(self.vocab))
        self.idf = np.log((n - df + 0.5) / (df + 0.5) + 1.0)  # Lucene's non-negative idf
        norm = k1 * (1 - b + b * dl / max(dl.mean(), 1e-9))
        w = tf.tocoo()
        weighted = w.data * (k1 + 1) / (w.data + norm[w.row]) * self.idf[w.col]
        self.weights = sparse.csc_matrix((weighted, (w.row, w.col)), shape=tf.shape)

    def scores(self, query: list) -> np.ndarray:
        ids = [self.vocab[t] for t in query if t in self.vocab]
        if not ids:
            return np.zeros(self.weights.shape[0])
        return np.asarray(self.weights[:, ids].sum(axis=1)).ravel()


def _rank(scores: np.ndarray) -> np.ndarray:
    return np.argsort(-scores, kind="stable")


class Strategy:
    name = ""

    def rank(self, text: str) -> list:
        raise NotImplementedError


class BM25Strategy(Strategy):
    name = "bm25"

    def __init__(self, docs: list, k1=1.2, b=0.75, tok=tokens):
        self.tok = tok
        self.index = BM25([tok(d) for d in docs], k1, b)

    def rank(self, text):
        return _rank(self.index.scores(self.tok(text))).tolist()


class CharStrategy(Strategy):
    name = "char"

    def __init__(self, docs: list):
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, lowercase=True)
        self.matrix = self.vec.fit_transform(docs)

    def rank(self, text):
        return _rank((self.matrix @ self.vec.transform([text]).T).toarray().ravel()).tolist()


class RouterBM25(Strategy):
    """Stage 1 ranks resource groups by BM25 over each group's concatenated cards; stage 2 is BM25 inside them."""
    name = "router_bm25"

    def __init__(self, docs: list, groups_of: list, groups: int = 3, tok=tokens):
        self.groups_k, self.tok = groups, tok
        self.ops = BM25Strategy(docs, tok=tok)
        self.group_names = sorted(set(groups_of))
        gi = {g: n for n, g in enumerate(self.group_names)}
        member = [[] for _ in self.group_names]
        gdocs = [[] for _ in self.group_names]
        for i, (d, g) in enumerate(zip(docs, groups_of)):
            member[gi[g]].append(i)
            gdocs[gi[g]] += tok(d)
        self.members = [np.array(m) for m in member]
        self.index = BM25(gdocs)

    def rank(self, text):
        q = self.tok(text)
        chosen = _rank(self.index.scores(q))[:self.groups_k]
        inside = np.concatenate([self.members[g] for g in chosen])
        op_scores = self.ops.index.scores(q)
        first = inside[_rank(op_scores[inside])].tolist()
        seen = set(first)
        return first + [i for i in _rank(op_scores).tolist() if i not in seen]


class Hybrid(Strategy):
    """Reciprocal-rank fusion: no score calibration needed between the two retrievers."""
    name = "hybrid"

    def __init__(self, a: Strategy, b: Strategy, k: int = 60):
        self.a, self.b, self.k = a, b, k

    def rank(self, text):
        score = {}
        for ranking in (self.a.rank(text), self.b.rank(text)):
            for r, i in enumerate(ranking):
                score[i] = score.get(i, 0.0) + 1.0 / (self.k + r + 1)
        return sorted(score, key=lambda i: (-score[i], i))


class Glossed(Strategy):
    """Any strategy, built on glossary-expanded cards, with Stripe id prefixes expanded in the request."""

    def __init__(self, inner: Strategy):
        self.inner, self.name = inner, inner.name + "+glossary"

    def rank(self, text):
        return self.inner.rank(glossary.expand_request(text))


class Fixed(Strategy):
    """P8c fixes: the request gets SDK/client-concept aliases; the inner strategy was built with the v2 stemmer."""

    def __init__(self, inner: Strategy):
        self.inner, self.name = inner, inner.name + "+fix"

    def rank(self, text):
        return self.inner.rank(sdk_aliases.expand(text))


def build(name: str, cards, fields="summary+path+desc+params", groups: int = 3) -> Strategy:
    base, *mods = name.split("+")
    if set(mods) - {"glossary", "fix"}:
        raise ValueError(name)
    gloss, fix = "glossary" in mods, "fix" in mods
    tok = tokens_v2 if fix else tokens
    f = FIELDS[fields]
    docs = [card_text(c, f) + (" " + glossary.card_aliases(c) if gloss else "") for c in cards]
    if base == "bm25":
        s = BM25Strategy(docs, tok=tok)
    elif base == "char":
        s = CharStrategy(docs)
    elif base == "router_bm25":
        s = RouterBM25(docs, [c.group for c in cards], groups, tok=tok)
    elif base == "hybrid":
        s = Hybrid(BM25Strategy(docs, tok=tok), CharStrategy(docs))
    else:
        raise ValueError(name)
    s = Glossed(s) if gloss else s
    return Fixed(s) if fix else s


STRATEGIES = ("bm25", "char", "router_bm25", "hybrid",
              "bm25+glossary", "char+glossary", "router_bm25+glossary", "hybrid+glossary")
FIXED = ("bm25+glossary+fix", "router_bm25+glossary+fix", "hybrid+glossary+fix")  # P8c
