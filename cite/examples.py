"""Real answers saved from the evaluation, so the page works with no key."""
import json
from functools import lru_cache

from .answer import Answer, check
from .build import ROOT

RUN = ROOT / "evals" / "results" / "opus-5.6"
SHOWN = ["d03", "d02", "t03", "t14", "d04", "t42"]


@lru_cache
def examples() -> list[dict]:
    """All 68, with the ones the page shows first in front."""
    questions = {q["id"]: q["question"] for q in json.loads((ROOT / "evals/questions.json").read_text("utf-8"))}
    answers = json.loads((RUN / "answers.json").read_text("utf-8"))
    searches = json.loads((RUN / "searches.json").read_text("utf-8"))
    return [{"question": questions[i], "searches": searches[i], **check(Answer(**answers[i]))}
            for i in [*SHOWN, *(i for i in questions if i not in SHOWN)]]
