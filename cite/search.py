"""Find the passages that matter: word matching and meaning, merged. Runs on a laptop, no key.

Word matching (BM25) finds the exact legal term. Embeddings find the passage when the question uses
other words. Each ranks all passages and the two rankings are merged by position (reciprocal rank
fusion), so neither has to produce comparable scores.
"""
import logging
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

from .law import load, parse_source

STOP = set("""a an the of to in on for and or by with at from as is are was were be been being it its this that these
those which who whom whose what when where how why do does did can could may might shall should will would must i me my
we our you your he she they them their his her not no if then than so such any all there here have has had about into
under up out over also""".split())
RRF = 60
LAW_NAMES = {"gdpr": "gdpr", "general data protection regulation": "gdpr", "ai act": "aiact",
             "artificial intelligence act": "aiact", "eprivacy": "eprivacy", "e-privacy": "eprivacy",
             "cookie directive": "eprivacy"}


def words(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def stem(word: str) -> str:
    """Enough English to match 'fines' with 'fine' and 'processing' with 'process'."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    for end in ("ing", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 4 and not word.endswith("ss"):
            word = word[: -len(end)]
            break
    return word[:-1] if len(word) > 4 and word.endswith("e") else word


def indexed_text(passage: dict) -> str:
    data = load()
    article = data["by_article"][passage["article"]]
    law = data["laws"][article["law"]]["short"]
    return f"{law}. {article['title']}. {passage['opening']} {passage['text']}"


class Words:
    def __init__(self, texts: list[str], k1=1.2, b=0.75):
        docs = [Counter(words(t)) for t in texts]
        sizes = np.array([sum(d.values()) for d in docs], dtype=float)
        self.length = k1 * (1 - b + b * sizes / sizes.mean())
        self.k1, self.n, self.postings = k1, len(docs), {}
        for i, doc in enumerate(docs):
            for word, count in doc.items():
                self.postings.setdefault(word, []).append((i, count))

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(self.n)
        for word in set(words(query)):
            posting = self.postings.get(word, [])
            idf = math.log(1 + (self.n - len(posting) + 0.5) / (len(posting) + 0.5))
            for i, count in posting:
                out[i] += idf * count * (self.k1 + 1) / (count + self.length[i])
        return out


class Meaning:
    """WordLlama: 16 MB of word vectors that ship inside its Python package."""

    def __init__(self, texts: list[str]):
        import wordllama
        logging.getLogger("wordllama").setLevel(logging.ERROR)
        # Pointing the cache at the package itself uses the bundled files instead of downloading them.
        self.model = wordllama.WordLlama.load(cache_dir=Path(wordllama.__file__).parent, disable_download=True)
        self.vectors = self.embed(texts)

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.model.embed(texts, norm=True)

    def scores(self, query: str) -> np.ndarray:
        return self.vectors @ self.embed([query])[0]


@lru_cache
def index() -> tuple[Words, Meaning]:
    texts = [indexed_text(p) for p in load()["passages"]]
    return Words(texts), Meaning(texts)


def named_articles(query: str) -> list[str]:
    """'Article 27 GDPR' is a request for that article, not a search."""
    low = query.lower()
    laws = [key for name, key in LAW_NAMES.items() if name in low]
    found = []
    for kind, number in re.findall(r"\b(art(?:icle)?\.?|annex)\s*(\d+[a-z]?|[ivxl]+)\b", low):
        if kind == "annex":
            found.append(f"aiact:annex-{number.upper()}")
        else:
            found += [f"{law}:{number}" for law in laws or load()["laws"]]
    return [a for a in dict.fromkeys(found) if parse_source(a)]


def search(queries: str | list[str], k: int = 12, how: str = "both") -> list[dict]:
    """The k best passages for one question, or for several wordings of it."""
    queries = [queries] if isinstance(queries, str) else queries
    passages = load()["passages"]
    by_words, by_meaning = index()
    total = np.zeros(len(passages))
    for query in queries:
        rankings = []
        if how in ("both", "words"):
            rankings.append(by_words.scores(query))
        if how in ("both", "meaning"):
            rankings.append(by_meaning.scores(query))
        for scores in rankings:
            order = np.argsort(-scores, kind="stable")
            rank = np.empty(len(order))
            rank[order] = np.arange(1, len(order) + 1)
            total += np.where(scores > 0, 1 / (RRF + rank), 0)
        for article in named_articles(query) if how == "both" else []:
            total += np.array([p["article"] == article for p in passages]) * 1.0
    best = np.argsort(-total, kind="stable")[:k]
    return [passages[i] for i in best if total[i] > 0]
