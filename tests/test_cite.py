import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from cite import web
from cite.answer import CALENDAR, Answer, NoAnswer, Point, Searches, ask, check, find
from cite.build import OUT, build
from cite.examples import examples
from cite.law import check_quote, label, load, parse_source
from cite.mcp_server import server
from cite.search import search
from evals.run import QUESTIONS, covers, grade, real

QUOTE = "not later than 72 hours after having become aware of it"


def test_every_article_is_there():
    ids = [a["id"] for a in load()["articles"]]
    assert len(ids) == len(set(ids)) == 255
    assert all(f"gdpr:{n}" in ids for n in range(1, 100))
    assert all(f"aiact:{n}" in ids for n in range(1, 114))


def test_saved_text_is_what_the_official_pages_say(tmp_path, monkeypatch):
    saved = json.loads(OUT.read_text("utf-8"))
    monkeypatch.setattr("cite.build.OUT", tmp_path / "law.json")
    assert json.loads(json.dumps(build())) == saved


def test_amended_text_is_marked():
    lines = load()["by_article"]["aiact:113"]["lines"]
    delayed = next(l for l in lines if l["text"].startswith("2 December 2027"))
    assert delayed["amended"]


def test_sources():
    assert parse_source("aiact:5(1)(f)") == ("aiact:5", "(1)(f)")
    assert parse_source("gdpr:100") is None
    assert parse_source("aiact:5; drop") is None
    assert label("aiact:annex-III(4)(a)") == "AI Act, Annex III(4)(a)"


@pytest.mark.parametrize("source, quote, status", [
    ("gdpr:33(1)", QUOTE, "exact"),
    ("gdpr:33(1)", QUOTE.upper().replace(" ", "  "), "exact"),
    ("gdpr:33(2)", QUOTE, "elsewhere"),
    ("gdpr:33(1)", QUOTE.replace("72", "48"), "missing"),
    ("gdpr:34(1)", QUOTE, "elsewhere"),
    ("gdpr:999", QUOTE, "elsewhere"),
    ("aiact:113", "2 December 2027", "short"),
    # Cut inside a word or a number, these would say something the law does not.
    ("gdpr:4", "lawful destruction, loss, alteration, unauthorised disclosure of", "missing"),
    ("aiact:20", "compliance and of any relevant corrective action taken", "missing"),
    ("aiact:99(3)", "administrative fines of up to EUR 35 000 0", "missing"),
    ("aiact:99(3)", "administrative fines of up to EUR 35 000", "missing"),
    ("aiact:113", "It shall apply from 2 August 202", "missing"),
    # Copied from the page with the letter of the point.
    ("gdpr:22(2)", "if the decision: (a) is necessary for entering into, or performance of, a contract", "exact"),
    ("gdpr:22(2)", "if the decision: (b) is necessary for entering into, or performance of, a contract", "missing"),
])
def test_quote_check(source, quote, status):
    assert check_quote(source, quote).status == status


def test_highlight_covers_the_quote():
    found = check_quote("gdpr:33(1)", QUOTE)
    (line, start, end), = found.spans
    assert load()["by_article"]["gdpr:33"]["lines"][line]["text"][start:end] == QUOTE


def test_a_misplaced_quote_gets_its_real_place():
    assert check_quote("aiact:5(1)", QUOTE).source == "gdpr:33(1)"


def test_search():
    assert "gdpr:33(1)" in [p["id"] for p in search("notify a personal data breach within 72 hours", 3)]
    assert search("What does Article 27 of the GDPR say?", 1)[0]["article"] == "gdpr:27"
    assert search("zzzz qqqq", 5, "words") == []


def test_calendar_comes_with_the_ai_act_only():
    found = {p["article"] for p in find("emotion recognition in the workplace", [])}
    assert set(CALENDAR) <= found
    found = {p["article"] for p in find("right to erasure of personal data GDPR Article 17", [], 1)}
    assert not set(CALENDAR) & found


class Claude:
    """Answers with what it is given, and keeps what it was asked."""

    def __init__(self, answer, stop="end_turn"):
        self.replies = [Searches(searches=["notify the supervisory authority of a personal data breach without undue delay"]), answer]
        self.asked, self.stop, self.messages = [], stop, self

    def parse(self, **request):
        self.asked.append(request)
        return SimpleNamespace(stop_reason=self.stop, parsed_output=self.replies.pop(0))


def answer_with(source, quote, verdict="answered"):
    return Answer(verdict=verdict, answer="Within 72 hours.", missing="",
                  points=[Point(text="72 hours", source=source, quote=quote)])


def test_ask_sends_passages_and_checks_the_answer():
    claude = Claude(answer_with("gdpr:33(1)", QUOTE))
    result = ask("How fast must we report stolen data?", claude)
    assert result["verdict"] == "answered" and result["points"][0]["status"] == "exact"
    assert "72 hours" in claude.asked[1]["messages"][0]["content"]


def test_an_answer_with_no_real_quote_is_not_an_answer():
    result = ask("How fast?", Claude(answer_with("gdpr:33(1)", "within 48 hours of the personal data breach")))
    assert result["verdict"] == "unproven"


def test_a_cut_reply_is_an_error():
    with pytest.raises(NoAnswer):
        ask("How fast?", Claude(answer_with("gdpr:33(1)", QUOTE), stop="max_tokens"))


def test_examples_hold_up():
    shown = examples()
    assert len(shown) == 68 and {e["verdict"] for e in shown[:6]} == {"answered", "not_in_texts"}
    assert all(p["status"] == "exact" for e in shown for p in e["points"])


@pytest.fixture
def page(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    return TestClient(web.app, base_url="http://localhost")


def test_page_works_without_a_key(page):
    assert "Cite the Article" in page.get("/").text
    assert page.get("/api/start").json()["can_answer"] is False
    found = page.post("/api/ask", json={"question": "How long can a shop keep my address?"}).json()
    assert found["verdict"] == "search_only" and found["passages"]
    assert page.get("/api/law/gdpr:33").json()["ref"] == "Article 33"
    assert page.get("/api/law/gdpr:999").status_code == 404
    assert page.post("/api/check", json={"source": "gdpr:33(1)", "quote": QUOTE}).json()["status"] == "exact"


def test_page_answers_only_to_this_computer(page):
    assert page.get("/api/start", headers={"Host": "evil.example"}).status_code == 400


def test_broken_characters_do_no_harm(page):
    body = b'{"question": "How long \\ud800 can they keep it?"}'
    assert page.post("/api/ask", content=body, headers={"Content-Type": "application/json"}).status_code == 422


def test_page_says_why_it_failed(page, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    def fail(question):
        raise NoAnswer("Claude stopped without a usable answer (refusal).")
    monkeypatch.setattr(web, "ask", fail)
    reply = page.post("/api/ask", json={"question": "Anything at all?"})
    assert reply.status_code == 502 and "refusal" in reply.json()["detail"]


def test_tools_for_claude():
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == {"search_law", "read_article", "verify_quote"}


def test_answer_key_points_at_real_law():
    for q in QUESTIONS:
        assert q["in_texts"] == bool(q["needs"])
        assert all(parse_source(source) for group in q["needs"] for source in group)
    assert covers("gdpr:33(1)(a)", "gdpr:33(1)") and not covers("gdpr:33", "gdpr:33(1)")


def test_a_shortened_quote_is_not_a_false_one():
    assert real("gdpr:33(1)", "the controller shall without undue delay ... " + QUOTE)
    assert not real("gdpr:33(1)", "the controller shall within two days ... " + QUOTE)


def test_published_results():
    score = grade("opus-5.6")["score"]
    assert score["cited"] == [40, 40] and score["false"] == [0, 188]
