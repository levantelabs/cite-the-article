"""Measure the search and the answers. See evals/README.md for what the numbers do and do not show.

python -m evals.run search [dev]               how often the right paragraph is among the passages
python -m evals.run export NAME            write the prompts that answer the questions, using NAME's searches
python -m evals.run api NAME               run the app's own path over every question (needs a key, costs money)
python -m evals.run grade [NAME ...]       mark the saved answers
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

from cite.answer import ANSWER, PASSAGES, Answer, ask, check, find, prompt
from cite.law import MIN_QUOTE, check_quote, normal, parse_source
from cite.search import search

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
TODAY = date(2026, 12, 23)
QUESTIONS = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))


def covers(source: str, wanted: str) -> bool:
    """Is `source` the wanted provision, or a part of it?"""
    got, want = parse_source(source or ""), parse_source(wanted)
    return bool(got and got[0] == want[0] and got[1].startswith(want[1]))


def found(sources: list[str], question: dict) -> bool:
    return all(any(covers(s, w) for s in sources for w in group) for group in question["needs"])


def pick(which: str) -> list[dict]:
    return [q for q in QUESTIONS if q["set"] == which]


def searches_of(name: str) -> dict:
    return json.loads((RESULTS / name / "searches.json").read_text(encoding="utf-8"))


def measure_search(sets=("dev", "test")):
    named = sorted(p.parent.name for p in RESULTS.glob("*/searches.json"))
    for which in sets:
        questions = [q for q in pick(which) if q["in_texts"]]
        print(f"\n{which}: {len(questions)} questions with an answer in the texts")
        for how, title in (("words", "words only"), ("meaning", "meaning only"), ("both", "both")):
            row(title, [[p["id"] for p in search(q["question"], 50, how)] for q in questions], questions)
        for name in named:
            extra = searches_of(name)
            row(f"as the app does it, {name}", None, questions,
                lambda q, k, extra=extra: [p["id"] for p in find(q["question"], extra[q["id"]], k)])


def row(title, rankings, questions, finder=None):
    cuts = (5, PASSAGES, 30)
    if finder:
        hits = {k: sum(found(finder(q, k), q) for q in questions) for k in cuts}
    else:
        hits = {k: sum(found(r[:k], q) for r, q in zip(rankings, questions)) for k in cuts}
    print(f"  {title:34}", "  ".join(f"top {k}: {n}/{len(questions)}" for k, n in hits.items()))


def export(name: str):
    folder = RESULTS / name
    extra = searches_of(name)
    lines = [ANSWER, "\n\nAnswer every question below on its own.\n"]
    for q in QUESTIONS:
        lines.append(f"\n===== {q['id']} =====\n" + prompt(q["question"], find(q["question"], extra[q["id"]]), TODAY))
    (folder / "prompts.txt").write_text("\n".join(lines), encoding="utf-8")


def real(source: str, quote: str) -> bool:
    """Are the words in the law? A quote shortened with "..." is fair if every part is there."""
    parts = [p for p in re.split(r"\.\.\.|…|\[[^\]]*\]", quote) if len(normal(p)) >= MIN_QUOTE] or [quote]
    return all(check_quote(source, p).status != "missing" for p in parts)


def grade(name: str, which="test") -> dict:
    answers = json.loads((RESULTS / name / "answers.json").read_text(encoding="utf-8"))
    tally = {k: [0, 0] for k in ("answered", "cited", "fact", "changed", "refused", "false", "place")}
    misses = []

    def mark(key, good, question, why):
        tally[key][0] += bool(good)
        tally[key][1] += 1
        if not good:
            misses.append(f"{question['id']} {key}: {why}")

    for q in pick(which):
        raw = answers[q["id"]]
        result = check(Answer(**raw))
        if not q["in_texts"]:
            mark("refused", result["verdict"] == "not_in_texts", q, result["answer"])
            continue
        # What the model claimed, not what the check repaired, decides whether the citation is right.
        claimed = [p["source"] for p in raw["points"]]
        text = " ".join([raw["answer"], *(p["text"] for p in raw["points"])])
        said = raw["verdict"] != "not_in_texts"
        cited = said and found(claimed, q)
        fact = all(re.search(f, text, re.I) for f in q["facts"])
        mark("answered", said, q, result["verdict"])
        mark("cited", cited, q, str(claimed))
        if q["facts"]:
            mark("fact", said and fact, q, raw["answer"])
        if q["changed"]:
            mark("changed", cited and fact, q, f"{claimed} {raw['answer']}")
        for p in result["points"]:
            if p["quote"].strip():  # from memory, a model may say it cannot quote; that is not a false quote
                tally["false"][1] += 1
                if not real(p["source"], p["quote"]):
                    tally["false"][0] += 1
                    misses.append(f"{q['id']} false quote: {p['quote']}")
                mark("place", p["status"] == "exact", q, p["source"])
    return {"score": tally, "misses": misses}


NAMES = {"answered": "gives an answer when there is one", "cited": "cites the right provision",
         "fact": "states the checkable fact", "changed": "right on what changed in 2026",
         "refused": "says it is not in the texts", "false": "quotes with words not in the law",
         "place": "quotes unbroken and at the cited place"}


def main(argv: list[str]):
    command, names = (argv or ["grade"])[0], argv[1:]
    if command == "search":
        measure_search(names or ("dev", "test"))
    elif command == "export":
        export(names[0])
    elif command == "api":
        folder = RESULTS / names[0]
        folder.mkdir(parents=True, exist_ok=True)
        done = {q["id"]: ask(q["question"], today=TODAY) for q in QUESTIONS}
        (folder / "searches.json").write_text(json.dumps({k: v["searches"] for k, v in done.items()}, indent=1), "utf-8")
        (folder / "answers.json").write_text(json.dumps(
            {k: {f: v[f] for f in ("verdict", "answer", "points", "missing")} for k, v in done.items()},
            ensure_ascii=False, indent=1), "utf-8")
    elif command == "grade":
        names = names or sorted(p.parent.name for p in RESULTS.glob("*/answers.json"))
        for name in names:
            for which in ("dev", "test"):
                result = grade(name, which)
                print(f"\n{name}, {which}")
                for key, (good, total) in result["score"].items():
                    print(f"  {NAMES[key]:38} {good}/{total}")
                for miss in result["misses"]:
                    print("    -", miss[:300])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
