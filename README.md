# Cite the Article

Ask a question about the EU AI Act, the GDPR or the ePrivacy Directive in plain words, and get an answer with the exact paragraph behind it. **Code checks every quote against the law before you see it, word by word.**

It uses the AI Act as amended in July 2026, when several deadlines moved. If the three laws do not answer a question, it says so. I built it with Claude Code, because models already sound right about these laws, and sounding right is not enough when someone has to act on the answer.

**[Try it](#try-it) · [Does it work?](#does-it-work) · [How it works](#how-it-works) · [Use it from Claude](#use-it-from-claude)**

![An answer about AI in hiring, next to Article 113 of the AI Act. Changing 2027 to 2028 in the quote turns its mark from "Word for word" to "Not in the law"](docs/img/quote-check.gif)

## Try it

No key and no account. It comes with 68 questions already answered by Claude Opus 5.6.

```bash
git clone https://github.com/levantelabs/cite-the-article.git
cd cite-the-article
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
cite
```

It opens at http://127.0.0.1:8650. To ask your own questions, set `ANTHROPIC_API_KEY` first. Without a key, your own questions only return the closest passages, which often miss.

## Three things to try

**Change a word in a quote**, as in the picture above. Turn 2027 into 2028 and the page tells you at once that the law does not say that. Plain code does this check, so no model marks its own work.

**Ask for a rule that does not exist.** Many people believe the GDPR sets a number of years for keeping CVs. It does not.

<img src="docs/img/not-in-the-law.png" width="640" alt="The answer to a question about a five-year limit for CVs: not in these three laws">

**Ask when something starts to apply.** The AI Act's dates sit in two articles, far from the rules they govern. A blue line marks the text that changed in July 2026.

## Does it work?

There are 68 questions, each with the paragraph that answers it. 16 were used to build the tool. The other 52 were fixed before measuring: 40 have an answer in the laws and 12 do not. Each model answered them twice, from memory and with the passages this tool finds.

| 52 test questions | Haiku 5.5<br>memory → tool | Sonnet 5.6<br>memory → tool | Opus 5.6<br>memory → tool |
|---|---|---|---|
| Cites the right provision | 36 → 38 of 40 | 38 → 40 of 40 | 38 → 40 of 40 |
| Right about what changed in 2026 | **3 → 10 of 10** | 8 → 10 of 10 | 8 → 10 of 10 |
| Says so when the laws have no answer | 5 → 11 of 12 | 9 → 10 of 12 | 12 → 12 of 12 |
| Quotes with words that are not in the law | 3 of 36 → 0 of 138 | 10 of 84 → 0 of 162 | 12 of 127 → 0 of 188 |

What I take from this:

- **Large models already know these laws well.** Opus names the right article from memory almost every time; the four misses in its column are two answers with the wrong point number or none. What the tool adds there is proof.
- **The smallest model gains the most.** It goes from 3 to 10 on the 2026 changes.
- **False quotes gather where the law has just changed.** From memory, Opus got 9 of 26 quotes wrong on the 2026 changes and 3 of 101 on everything else. Many look like the old text, or close to the new one, under a right answer. That is hard to spot, because it looks like proof.

**What the numbers do not show.** The questions and the answer key were written with Claude, as the tool was, and no lawyer has reviewed them. The set is small. The answers came from Claude Code sessions given the same instructions and passages as the app, about 34 questions at a time; the app's own API calls have only been tested with a stand-in for Claude.

[Every question, every answer and how they were marked →](evals/README.md)

## How it works

```mermaid
flowchart LR
    Q[Your question] --> R[Claude rewrites it<br>in legal terms]
    R --> S[Search 1,669 passages<br>by words and by meaning]
    S --> A[Claude answers from<br>those passages, with quotes]
    A --> C{Code looks up<br>every quote}
    C -->|found| P[Shown with its article]
    C -->|not found| X[Marked: not in the law]
```

- **The rewrite matters most.** No article says "cookies on a phone"; the law says "terminal equipment". With the question alone, the right paragraph is among the 14 passages found for 21 of 40 questions. With the rewrite, for 36 to 38.
- **Search by meaning did not earn its place in this test.** Once the question is rewritten, adding it to word search finds one more for Sonnet and Opus, and two fewer for Haiku. It is still there because 40 questions are too few to settle it.
- **The AI Act's calendar always travels with it.** An early test got a rule right and its date wrong, so the two articles with the dates are added whenever that law comes up. That takes the search to between 38 and 40 of 40.
- **An answer with no quote that holds is not shown.** The page says it could not be proved.

Python, FastAPI, NumPy and the Claude API. Search runs on your computer, with no vector database.

## Use it from Claude

The same law as three tools for Claude Code: search, read an article, verify a quote. No API key needed. Run this once, with the environment active, and it works from any project:

```bash
claude mcp add --scope user cite-the-article -- "$(which cite)" mcp
```

Then ask Claude: *"Does our cookie banner need consent for analytics? Check it with cite-the-article."*

## Limits

- **This is not legal advice.** Consolidated texts are for reference; only the Official Journal is binding.
- The check proves that the words are in the law. It does not prove that they support the claim next to them, or that no exception follows. You still have to read them.
- The short answer above the quotes is Claude's own summary, and nothing checks it word by word.
- Only three laws: no recitals, national laws, court rulings or guidance. A real case usually needs some of those.
- The AI Act is the version of 27 July 2026. A later change will not appear until the text is updated.
- English only. Tested on Linux with Python 3.13.

## License

Code: [MIT](LICENSE). Laws: © European Union, CC BY 4.0. Details in [CREDITS.md](CREDITS.md).
