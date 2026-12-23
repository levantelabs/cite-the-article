"""The same law, for Claude itself: three tools over MCP. Claude does the reasoning, so no key is needed.

claude mcp add cite-the-article -- "$(which cite)" mcp
"""
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .answer import CALENDAR, find, law_text, show
from .law import check_quote, label, parse_source

server = MCPServer(
    "cite-the-article",
    instructions=(
        "The current text of the EU AI Act (as amended in July 2026), the GDPR and the ePrivacy Directive. "
        "Search in the vocabulary of the law ('terminal equipment', not 'phone'), trying a few wordings. "
        "Before you state what the law says, copy a quote and run verify_quote on it; do not present a quote that is "
        "missing. If the search finds nothing that answers the question, say the three texts do not cover it. "
        f"Dates of application of the AI Act are in {' and '.join(CALENDAR)}. This is not legal advice."),
)


@server.tool()
def search_law(searches: list[str]) -> list[dict]:
    """Find passages of the AI Act, GDPR and ePrivacy Directive. Give one to four wordings of the same need."""
    if not searches:
        return []
    return [show(p) for p in find(searches[0], searches[1:4])]


@server.tool()
def read_article(source: str) -> dict:
    """Read a whole article or annex, by id: aiact:5, gdpr:33, eprivacy:5 or aiact:annex-III."""
    if not parse_source(source):
        raise ToolError(f"No such article: {source}. Ids look like aiact:5, gdpr:33(1) or aiact:annex-III.")
    return law_text(source)


@server.tool()
def verify_quote(source: str, quote: str) -> dict:
    """Check that a quote is in the law word for word, and where. Exact matching, no model."""
    found = check_quote(source, quote)
    meaning = {"exact": "The words are there.",
               "elsewhere": "The words are in the law, but at the reference given here.",
               "missing": "These words are in none of the three laws.",
               "short": "Too short to check. Give a longer run of words."}
    return {"status": found.status, "source": found.source, "citation": label(found.source),
            "meaning": meaning[found.status]}
