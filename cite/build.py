"""Turn the consolidated EUR-Lex pages into articles and searchable passages.

Each line of law keeps its own reference ("5(1)(f)") and whether an amendment touched it, which
EUR-Lex marks in the page with arrows such as ▼M1. Run with `python -m cite build`.
"""
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "source"
OUT = ROOT / "data" / "law.json"

LAWS = {
    "aiact": {
        "short": "AI Act",
        "name": "Regulation (EU) 2024/1689 (Artificial Intelligence Act)",
        "celex": "02024R1689-20260727",
        "as_of": "2026-07-27",
        # Amendments that count as "recent": the ones a reader may not know about yet.
        "recent": {"32026R1744": "Regulation (EU) 2026/1744"},
    },
    "gdpr": {
        "short": "GDPR",
        "name": "Regulation (EU) 2016/679 (General Data Protection Regulation)",
        "celex": "02016R0679-20160504",
        "as_of": "2016-05-04",
        "recent": {},
    },
    "eprivacy": {
        "short": "ePrivacy",
        "name": "Directive 2002/58/EC (ePrivacy Directive)",
        "celex": "02002L0058-20091219",
        "as_of": "2009-12-19",
        "recent": {},
    },
}
# A paragraph longer than this is split into its points, each carrying the opening words.
SPLIT_OVER = 1100


def clean(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = re.sub(r"[►▼◄][A-Z]?\d*", "", text)  # correction marks inside a sentence
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\(\s+\d{1,2}\)|\(\s*\)", "", text)  # footnote numbers
    return re.sub(r"\s+([,.;:)])", r"\1", text).strip()


def classes(node) -> list[str]:
    return node.get("class") or []


# EUR-Lex prints this annex's title as its first line of text instead of as a title.
TITLES = {"aiact:annex-XIV": "Codes, categories and types of AI systems for notified bodies"}


class Reader:
    """Walks one page in order, because an amendment arrow applies until the next arrow."""

    def __init__(self):
        self.source = None

    def lines(self, node, path=()):
        """Yield {path, text, source} for every piece of text under `node`."""
        buffer = []

        def flush():
            text = clean("".join(buffer))
            buffer.clear()
            if text:
                yield {"path": path, "text": text, "source": self.source}

        for child in list(node.children):
            if isinstance(child, NavigableString):
                buffer.append(str(child))
                continue
            kind = classes(child)
            if "modref" in kind:
                yield from flush()
                link = child.find("a", title=True)
                if link:
                    self.source = link["title"].split(":")[0]
                continue
            if child.name in ("script", "style", "hr", "col", "colgroup") or "eli-title" in kind:
                continue
            if "title-article-norm" in kind or "anchorarrow" in kind:
                continue
            label = None
            if "grid-list" in kind:
                first = child.find("div", class_="grid-list-column-1", recursive=False)
                body = child.find("div", class_="grid-list-column-2", recursive=False)
                label = clean(first.get_text())
            elif "norm" in kind and child.find("span", class_="no-parag", recursive=False):
                span = child.find("span", class_="no-parag", recursive=False)
                label = "(" + clean(span.get_text()).rstrip(".") + ")"
                span.extract()
                body = child
            if "superscript" in kind:
                # 10²⁵ would otherwise read as 1025. Any other superscript is a footnote number.
                power = clean(child.get_text())
                if re.search(r"\d$", "".join(buffer)) and power.isdigit():
                    buffer.append("^" + power)
                continue
            if label is not None:
                yield from flush()
                step = label if re.fullmatch(r"\(\w+\)", label) else None
                if step is None and re.fullmatch(r"\w{1,4}[.)]", label):
                    step = f"({label[:-1]})"
                yield from self.lines(body, path + ((step,) if step else ()))
            elif child.name in ("div", "p", "table", "tbody", "tr", "td"):
                yield from flush()
                yield from self.lines(child, path)
            else:
                buffer.append(child.get_text())
        yield from flush()


def read_law(key: str) -> list[dict]:
    soup = BeautifulSoup((SOURCE / f"{key}.html").read_text(encoding="utf-8"), "html.parser")
    reader, articles, chapter = Reader(), [], ""
    wanted = re.compile(r"^(art_\d+[a-z]*|anx_[IVXL]+[a-z]*)$")
    for node in soup.find_all(True):
        if "modref" in classes(node) and not node.find_parent(id=wanted):
            link = node.find("a", title=True)
            if link:
                reader.source = link["title"].split(":")[0]
        if not wanted.match(node.get("id") or ""):
            continue
        number = node["id"].split("_")[1]
        annex = node["id"].startswith("anx")
        if annex:
            heads = node.find_all("p", class_=re.compile("^title-annex"))
            title = clean(" ".join(h.get_text() for h in heads[1:])) or TITLES.get(f"{key}:annex-{number}", "")
            for h in heads:
                h.extract()
        else:
            title = clean(node.find("p", class_="stitle-article-norm").get_text())
        lines = list(reader.lines(node))
        # Unnumbered text after paragraph 3 is its next subparagraph, and is cited as paragraph 3.
        if any(re.match(r"\(\d", "".join(l["path"][:1])) for l in lines):
            current = ()
            for l in lines:
                if l["path"] and re.match(r"\(\d", l["path"][0]):
                    current = l["path"][:1]
                else:
                    l["path"] = current + l["path"]
        articles.append({
            "id": f"{key}:{'annex-' if annex else ''}{number}",
            "law": key,
            "ref": f"{'Annex' if annex else 'Article'} {number}",
            "title": title.rstrip("'"),
            "lines": [
                {"ref": "".join(l["path"]), "depth": len(l["path"]), "text": l["text"],
                 "amended": l["source"] in LAWS[key]["recent"]}
                for l in lines
            ],
        })
    return articles


def passages(article: dict) -> list[dict]:
    """Group lines by paragraph; split long paragraphs into points that keep the opening words."""
    groups: list[list[dict]] = []
    for line in article["lines"]:
        top = line["ref"].split(")")[0] + ")" if line["ref"] else ""
        if groups and groups[-1][0]["top"] == top:
            groups[-1].append({**line, "top": top})
        else:
            groups.append([{**line, "top": top}])

    out = []

    def add(lines, opening=""):
        ref = lines[0]["ref"]
        out.append({
            "id": f"{article['id']}{ref}" + (f"#{len(out)}" if any(p["id"] == f"{article['id']}{ref}" for p in out) else ""),
            "article": article["id"],
            "ref": article["ref"] + ref,
            "opening": opening,
            "text": "\n".join(l["text"] for l in lines),
            "amended": any(l["amended"] for l in lines),
        })

    def split(lines):
        depth = lines[0]["depth"]
        if sum(len(l["text"]) for l in lines) <= SPLIT_OVER or all(l["depth"] == depth for l in lines):
            add(lines)
            return
        opening = lines[0]["text"] if lines[1]["depth"] > depth else ""
        block = [lines[0]]
        for line in lines[1:]:
            if line["depth"] == depth + 1 and line["ref"] != block[0]["ref"]:
                add(block, opening if block[0]["depth"] > depth else "")
                block = [line]
            elif line["depth"] <= depth and block[0]["depth"] > depth:
                add(block, opening)
                block = [line]
            else:
                block.append(line)
        add(block, opening if block[0]["depth"] > depth else "")

    # An article with no numbered paragraphs is one unit, whatever its points are called.
    if groups and groups[0][0]["top"] == "" and article["lines"][-1]["ref"] and len(groups) > 1:
        split([l for g in groups for l in g])
    else:
        for group in groups:
            split(group)
    return out


def build() -> dict:
    articles = [a for key in LAWS for a in read_law(key)]
    data = {
        "laws": {k: {**{f: v[f] for f in ("short", "name", "celex", "as_of")},
                     "amended_by": list(v["recent"].values()),
                     "url": f"https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{v['celex']}"}
                 for k, v in LAWS.items()},
        "articles": articles,
        "passages": [p for a in articles for p in passages(a)],
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


if __name__ == "__main__":
    d = build()
    print(len(d["articles"]), "articles,", len(d["passages"]), "passages")
