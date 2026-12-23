"""The law as data: look up an article, or check that a quote is really in it."""
import json
import re
from dataclasses import dataclass
from functools import lru_cache

from .build import OUT

SOURCE_ID = re.compile(r"^(aiact|gdpr|eprivacy):(annex-[IVXL]+[a-z]*|\d+[a-z]*)((?:\(\w+\))*)(?:#\d+)?$")
MIN_QUOTE = 20


@lru_cache
def load() -> dict:
    data = json.loads(OUT.read_text(encoding="utf-8"))
    data["by_article"] = {a["id"]: a for a in data["articles"]}
    data["by_passage"] = {p["id"]: p for p in data["passages"]}
    return data


def parse_source(source: str) -> tuple[str, str] | None:
    """'aiact:5(1)(f)' -> ('aiact:5', '(1)(f)'), or None if there is no such article."""
    match = SOURCE_ID.match(source.strip().replace(" ", ""))
    if not match:
        return None
    article = f"{match[1]}:{match[2]}"
    return (article, match[3]) if article in load()["by_article"] else None


def label(source: str) -> str:
    """'aiact:5(1)(f)' -> 'AI Act, Article 5(1)(f)'."""
    parsed = parse_source(source)
    if not parsed:
        return source
    article = load()["by_article"][parsed[0]]
    return f"{load()['laws'][article['law']]['short']}, {article['ref']}{parsed[1]}"


def normal(text: str) -> str:
    """Differences that do not change the words: curly quotes, dashes, spacing."""
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("\xa0", " ")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip().rstrip(".;,:").lower()


@dataclass
class Check:
    status: str          # "exact", "elsewhere" or "missing"
    source: str          # where the words really are; the given source if they are nowhere
    spans: list[tuple[int, int, int]]  # where: line of the article, first and last character
    amended: bool = False


def check_quote(source: str, quote: str) -> Check:
    """Is this quote, word for word, in the place it is said to come from? No model involved."""
    parsed = parse_source(source)
    wanted = normal(quote)
    if not parsed or len(wanted) < MIN_QUOTE:
        return Check("missing", source, [])
    article_id, ref = parsed
    lines = load()["by_article"][article_id]["lines"]

    # A quote may run over several lines, so search the joined text and map back to the lines.
    joined, starts = "", []
    for line in lines:
        starts.append(len(joined))
        joined += normal_keep(line["text"]) + " "

    best = None
    at = joined.find(wanted)
    while at != -1:
        hit = [i for i, s in enumerate(starts)
               if s < at + len(wanted) and s + len(normal_keep(lines[i]["text"])) > at]
        inside = all(l["ref"].startswith(ref) or ref.startswith(l["ref"]) for l in (lines[i] for i in hit))
        spans = [(i, max(0, at - starts[i]), min(len(lines[i]["text"]), at + len(wanted) - starts[i])) for i in hit]
        amended = any(lines[i]["amended"] for i in hit)
        if inside:
            return Check("exact", f"{article_id}{ref}", spans, amended)
        best = best or Check("elsewhere", f"{article_id}{lines[hit[0]]['ref']}", spans, amended)
        at = joined.find(wanted, at + 1)
    return best or Check("missing", source, [])


def normal_keep(text: str) -> str:
    """Like normal(), but keeps the final punctuation so joined lines read as printed."""
    end = re.search(r"[.;,:]*\s*$", text)[0].strip()
    return normal(text) + end
