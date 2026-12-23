"""The page. Saved answers and search need nothing; new answers need an Anthropic key."""
import logging
import os
from pathlib import Path

import anthropic
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .answer import NoAnswer, ask, law_text, show
from .examples import SHOWN, examples
from .law import check_quote, label, parse_source
from .search import search

app = FastAPI(title="Cite the Article")
# Without this, a web page could point its own domain at this computer and spend your API credit.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
PAGE = Path(__file__).with_name("page.html")
log = logging.getLogger("cite")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Quote(BaseModel):
    source: str = Field(max_length=60)
    quote: str = Field(max_length=5000)


@app.exception_handler(RequestValidationError)
def not_valid(request, error):
    # FastAPI's own reply repeats the input, and fails if that input has broken characters.
    return JSONResponse({"detail": "Use 3 to 500 characters for a question, and up to 5,000 for a quote."}, 422)


def has_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/start")
def start():
    return {"can_answer": has_key(), "examples": examples(), "shown": len(SHOWN)}


@app.post("/api/ask")
def answer(body: Question):
    if not has_key():
        # One-line formalities ("This Directive is addressed to the Member States") match anything; leave them out.
        found = [p for p in search(body.question, 14) if len(p["text"]) > 60][:8]
        found = [{**show(p), "label": label(p["id"].split("#")[0])} for p in found]
        return {"question": body.question, "verdict": "search_only", "passages": found}
    try:
        return ask(body.question)
    except NoAnswer as error:
        raise HTTPException(502, str(error))
    except anthropic.AuthenticationError:
        raise HTTPException(502, "Anthropic did not accept the key.")
    except anthropic.RateLimitError:
        raise HTTPException(503, "Too many questions at once. Try again in a minute.")
    except anthropic.APIError as error:
        log.warning("Claude call failed: %s", error)
        raise HTTPException(502, "Claude could not be reached. Try again.")


@app.get("/api/law/{source}")
def law(source: str):
    if not parse_source(source):
        raise HTTPException(404, "There is no such article in the three laws.")
    return law_text(source)


@app.post("/api/check")
def verify(body: Quote):
    found = check_quote(body.source, body.quote)
    return {"status": found.status, "source": found.source, "label": label(found.source), "spans": found.spans,
            "amended": found.amended}
