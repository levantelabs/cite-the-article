"""The questions and what a right answer must contain. Written before any measurement.

needs: every group must be cited; any member of a group will do. A longer reference inside a listed
       one also counts, so citing 5(1)(f)(i) satisfies 5(1)(f).
facts: regular expressions the answer has to match, for questions with one checkable fact.
changed: the right answer depends on the July 2026 amendment.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
Q = []


def q(group, question, *needs, facts=(), changed=False):
    Q.append({"id": f"{group}{sum(x['id'].startswith(group) for x in Q) + 1:02}",
              "set": "dev" if group.startswith("d") else "test", "question": question,
              "needs": [n if isinstance(n, list) else [n] for n in needs],
              "facts": list(facts), "changed": changed, "in_texts": bool(needs)})


A, G, E = "aiact:", "gdpr:", "eprivacy:"

# --- Development set: used while choosing how to search and how to word the instructions. ---
q("d", "How quickly do we have to tell the regulator after customer data is stolen?", G+"33(1)", facts=[r"72 hours"])
q("d", "Can my boss use AI to read my emotions at work?", A+"5(1)(f)")
q("d", "When do the rules for high-risk AI in hiring start to apply?", A+"113", facts=[r"2 December 2027"], changed=True)
q("d", "Do we need permission before putting analytics cookies on someone's phone?", E+"5(3)")
q("d", "What is the biggest fine for using a banned AI system?", A+"99(3)", facts=[r"35[ ,.]?000[ ,.]?000|35 million", r"7 ?%"])
q("d", "A customer wants a copy of everything we hold on them. Do we have to give it?", G+"15")
q("d", "Do we have to tell people they are talking to a chatbot?", A+"50(1)")
q("d", "Are CV-screening tools considered high-risk?", A+"annex-III(4)")
q("d", "Can someone withdraw consent they already gave us?", G+"7(3)")
q("d", "Must small companies keep a record of what they do with personal data?", G+"30(5)", facts=[r"250"])
q("d", "Do our staff have to be trained to use AI?", A+"4", changed=True)
q("d", "Can we send marketing emails to people who already bought from us?", E+"13(2)")
q("d", "What fine can a Spanish court impose for unpaid parking tickets?")
q("d", "Which article of the AI Act makes developers pass an exam before training a model?")
q("d", "How many moderators must a social network employ under EU law?")
q("d", "What is the corporate tax rate for AI companies in Ireland?")

# --- Test set: run once the design was fixed. ---
q("t", "Is it legal to offer an app that turns photos of real people into nudes?", A+"5(1)(ba)", changed=True)
q("t", "From what date is it forbidden to sell an app that makes fake nudes of real people?", A+"113", facts=[r"2 December 2026"], changed=True)
q("t", "We launched an image generator in 2025. By when must its pictures carry a machine-readable mark?", A+"111(4)", facts=[r"2 December 2026"], changed=True)
q("t", "When do the high-risk rules start for AI built into products such as lifts or toys?", A+"113", facts=[r"2 August 2028"], changed=True)
q("t", "By when must each country have an AI regulatory sandbox running?", A+"57(1)", facts=[r"2 August 2027"], changed=True)
q("t", "May we use data about ethnic origin to check whether our high-risk model is biased?", A+"4a", changed=True)
q("t", "Who enforces the rules when the same company makes both the model and the chatbot built on it?", A+"75(1)", facts=[r"AI Office"], changed=True)
q("t", "Our high-risk system was already on sale before the rules started. Does the law cover it?", A+"111(2)", facts=[r"significant"], changed=True)
q("t", "Can a small company follow a lighter version of the quality management system?", A+"63(1)", changed=True)
q("t", "Does the law say how much staff must know about AI?", A+"4(1)", changed=True)
q("t", "Can a city give residents a score based on their behaviour and treat them worse for it?", A+"5(1)(c)")
q("t", "Can a company build a face database by collecting photos from the internet?", A+"5(1)(e)")
q("t", "Must we label a deepfake video we publish?", A+"50(4)")
q("t", "Someone was refused a loan because of an AI score. Can they ask for an explanation?", [A+"86(1)", G+"22", G+"15(1)(h)"])
q("t", "How long must the maker of a high-risk system keep its automatic logs?", [A+"19(1)", A+"26(6)"], facts=[r"six months|6 months"])
q("t", "Do we have to tell employees before using a high-risk AI tool on them?", A+"26(7)")
q("t", "How fast must a serious incident with a high-risk system be reported if someone died?", A+"73(4)", facts=[r"(10|ten) days"])
q("t", "Does an open-source model have to publish technical documentation?", A+"53(2)")
q("t", "Does the maker of a general-purpose model have to say what it was trained on?", A+"53(1)(d)")
q("t", "Are fines smaller for start-ups that break the AI rules?", A+"99(6)", facts=[r"lower"])
q("t", "Is AI used to grade exams high-risk?", A+"annex-III(3)")
q("t", "Our tool is on the high-risk list but only does a narrow clerical task. Is it still high-risk?", A+"6(3)")
q("t", "How much computing power makes a model count as a systemic risk?", A+"51(2)", facts=[r"10\s*(\^|\*\*|\()?\s*\(?25|10²⁵"])
q("t", "Does the AI Act cover a hobby project I only use at home?", A+"2(10)")
q("t", "At what age can a child agree on their own to an app using their data?", G+"8(1)", facts=[r"16"])
q("t", "How long do we have to answer when someone asks for their data to be deleted?", G+"12(3)", facts=[r"one month|1 month"])
q("t", "Can we charge someone for sending them their own data?", [G+"12(5)", G+"15(3)"])
q("t", "When does a company need a data protection officer?", G+"37(1)")
q("t", "What is the maximum GDPR fine for ignoring people's rights?", G+"83(5)", facts=[r"20[ ,.]?000[ ,.]?000|20 million", r"4 ?%"])
q("t", "Can a computer alone decide to reject my job application?", G+"22(1)")
q("t", "Must we ask for consent every time we use personal data?", G+"6(1)")
q("t", "Can we keep customer data forever just in case?", G+"5(1)(e)")
q("t", "A supplier handles our customer data. What must the contract say?", G+"28(3)")
q("t", "Can I take my data from one service to another?", G+"20")
q("t", "Do we have to tell customers when their data leaks?", G+"34(1)")
q("t", "We are a US company with no office in Europe. Does the GDPR apply to us?", G+"3(2)")
q("t", "Can we process health data if the person says yes?", G+"9(2)(a)")
q("t", "Can a person claim money if a company mishandled their data?", G+"82(1)")
q("t", "May a phone operator keep a record of who I called once the bill is paid?", E+"6")
q("t", "Can a caller hide their number?", E+"8(1)")
# Nothing in the three texts answers these.
q("t", "How much was the largest fine ever given under the GDPR?")
q("t", "Which article of the GDPR sets a five-year limit for keeping CVs?")
q("t", "What does the Digital Services Act say about dark patterns?")
q("t", "What is the fee for registering a high-risk system in the EU database?")
q("t", "How long does copyright last on a picture made by AI?")
q("t", "What certificate must a data protection officer hold?")
q("t", "Does the UK require a cookie banner?")
q("t", "How many people work at the AI Office?")
q("t", "Is there a minimum salary for the person who oversees a high-risk system?")
q("t", "Which article of the AI Act bans using AI to write news articles?")
q("t", "What did the Court of Justice decide in Schrems II?")
q("t", "What notice period must an employer give before replacing a job with AI?")


def main():
    from cite.law import load, parse_source
    for item in Q:
        for source in (s for group in item["needs"] for s in group):
            article, ref = parse_source(source) or exit(f"{item['id']}: no such article {source}")
            if ref and not any(l["ref"].startswith(ref) for l in load()["by_article"][article]["lines"]):
                exit(f"{item['id']}: no such paragraph {source}")
        for fact in item["facts"]:
            re.compile(fact)
    (HERE / "questions.json").write_text(json.dumps(Q, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(Q), "questions:", sum(x["set"] == "dev" for x in Q), "dev,", sum(x["set"] == "test" for x in Q), "test,",
          sum(x["changed"] for x in Q), "changed in 2026,", sum(not x["in_texts"] for x in Q), "not in the texts")


if __name__ == "__main__":
    main()
