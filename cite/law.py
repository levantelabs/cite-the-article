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
    """Differences that do not change the words: curly quotes, dashes, case, spacing and final punctuation."""
    return tidy(text).rstrip(" .;,:")


def tidy(text: str) -> str:
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("\xa0", " ")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip().lower()


@dataclass
class Check:
    status: str          # "exact", "elsewhere", "missing" or "short"
    source: str          # where the words really are; the given source if they are nowhere
    spans: list[tuple[int, int, int]]  # where: line of the article, first and last character
    amended: bool = False


def check_quote(source: str, quote: str) -> Check:
    """Is this quote, word for word, in the place it is said to come from? No model involved.

    Words that are in the law but not in that place come back as "elsewhere", with the right place.
    """
    # A quote copied from the page may start with the paragraph's own number, as in "1. " or "(1) ".
    wanted = re.sub(r"^(\d+[a-z]?\.|\(\d+[a-z]?\)) (?=\S)", "", normal(quote))
    if len(wanted) < MIN_QUOTE:
        return Check("short", source, [])
    parsed = parse_source(source)
    if parsed:
        found = find_in(parsed[0], parsed[1], wanted)
        if found:
            return found
    for article_id in load()["by_article"]:
        found = find_in(article_id, "", wanted)
        if found:
            return Check("elsewhere", found.source, found.spans, found.amended)
    return Check("missing", source, [])


@lru_cache(maxsize=None)
def joined(article_id: str, labelled: bool) -> tuple[str, list[tuple[int, int, int]]]:
    """An article as one string, so a quote may run over several lines, and where each line's words start and end."""
    text, places, before = "", [], None
    for line in load()["by_article"][article_id]["lines"]:
        own = re.search(r"\([a-z]+\)$", line["ref"])
        if labelled and own and line["ref"] != before:
            text += own[0] + " "
        before = line["ref"]
        words = tidy(line["text"])
        places.append((len(text), len(text) + len(words), len(line["text"])))
        text += words + " "
    return text, places


def find_in(article_id: str, ref: str, wanted: str) -> Check | None:
    lines, best = load()["by_article"][article_id]["lines"], None
    for labelled in (False, True):  # with and without the "(a)" printed before each point
        text, places = joined(article_id, labelled)
        at = text.find(wanted)
        while at != -1:
            end = at + len(wanted)
            hit = [i for i, (first, last, _) in enumerate(places) if first < end and last > at]
            if hit and whole_words(text, at, end):
                spans = [(i, max(0, at - places[i][0]), min(places[i][2], end - places[i][0])) for i in hit]
                amended = any(lines[i]["amended"] for i in hit)
                if all(lines[i]["ref"].startswith(ref) or ref.startswith(lines[i]["ref"]) for i in hit):
                    return Check("exact", f"{article_id}{ref or shared([lines[i]['ref'] for i in hit])}", spans, amended)
                best = best or Check("elsewhere", f"{article_id}{shared([lines[i]['ref'] for i in hit])}", spans, amended)
            at = text.find(wanted, at + 1)
    return best


def shared(refs: list[str]) -> str:
    """The narrowest reference that covers all of these."""
    common = refs[0]
    while not all(r.startswith(common) for r in refs):
        common = common[: common.rstrip(")").rfind("(")]
    return common


def whole_words(text: str, at: int, end: int) -> bool:
    """A quote may not start or stop inside a word or a number: "lawful" is not "unlawful"."""
    before, after = text[:at][-2:], text[end:][:2]
    if re.search(r"\w$", before) and text[at].isalnum() or re.match(r"\w", after) and text[end - 1].isalnum():
        return False
    if re.search(r"\w-$", before) or re.match(r"-\w", after):
        return False
    return not (text[at].isdigit() and re.search(r"\d[ .,]$", before)
                or text[end - 1].isdigit() and re.match(r"[ .,]\d", after))
