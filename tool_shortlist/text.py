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
