"""Tokenising shared by the retrievers and the dataset rules. Deliberately simple: lowercase words, a light plural
stemmer, a short stopword list. Anything smarter would be a model, and models are a separate (optional) tier."""
import re

STOP = set("""a an and are as at be by can do does for from get has have how i if in into is it its me my of on or our
please so that the their them then they this to up us want was we what when where which who why will with you your
""".split())


def camel_words(s: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)


def stem(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def tokens(text: str) -> list:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


# ---- v2 (P8c): chosen on the 43 "tuning" Stack Overflow titles only, then measured on a fresh draw ----------------
_KEEP_DOUBLE = set("lsz")


def stem_v2(w: str) -> str:
    """stem() plus -ing / -ed / final -e, so 'creating', 'created' and 'create' all become 'creat'. Never leaves a
    stem shorter than 4 letters ('string' and 'need' stay whole)."""
    w = stem(w)
    for suf in ("ing", "ed"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            w = w[: -len(suf)]
            if len(w) > 4 and w[-1] == w[-2] and w[-1] not in _KEEP_DOUBLE and w[-1] not in "aeiou":
                w = w[:-1]  # shipped -> ship
            break
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w


def tokens_v2(text: str) -> list:
    return [stem_v2(w) for w in re.findall(r"[a-z0-9]+", camel_words(text).lower()) if w not in STOP]
