# How it was measured

`questions.json` has 68 questions in everyday words. Each one names the provision that answers it and, where there is one, a fact the answer must state, such as a date.

| | Build | Test |
|---|---|---|
| Answer is in the laws | 12 | 40 |
| Of those, depends on the July 2026 changes | 2 | 10 |
| No answer in the laws, or assumes a rule that does not exist | 4 | 12 |

The questions and the answer key were committed before any answer was collected.

## Does the search find the paragraph?

Test questions with an answer: is the right provision among the 14 passages Claude reads?

| Search | Found |
|---|---|
| The question alone, by words | 23 of 40 |
| The question alone, by meaning | 23 of 40 |
| The question alone, both | 21 of 40 |
| As the app does it, rewritten by Haiku 5.5 | 38 of 40 |
| As the app does it, rewritten by Sonnet 5.6 | 40 of 40 |
| As the app does it, rewritten by Opus 5.6 | 40 of 40 |

"As the app does it" also adds the two articles with the AI Act's dates. That rule came from build question d03, but the first three rows had already been seen for the test questions when it was added.

With the rewrites and without those two articles, words alone find 38 (Haiku), 37 (Sonnet) and 37 (Opus); words and meaning together find 36, 38 and 38.

## Are the answers right?

`python -m evals.run grade` marks the saved answers with code:

- **Cites the right provision:** the cited source is the expected one or a part of it. A quote from the right article under the wrong paragraph fails.
- **Right about what changed in 2026:** right provision and right fact.
- **Says so when there is no answer:** the verdict has to be "not in the texts".
- **Quotes with words that are not in the law:** the check the app uses, which ignores case, spacing, the style of quotation marks and dashes, and final punctuation. To be fair to the answers from memory, a quote left empty is not counted, one shortened with "..." passes if every part is there, and right words cited to the wrong article do not count as false. Haiku left 17 of 53 quotes empty.

`memory-*` folders are the same questions and instructions with no passages.

## Read the numbers with these limits

- **One source.** The tool, the questions and the key were all made with Claude. A separate review compared 22 keys with the law and found none wrong, but it was also done by Claude. No lawyer has checked them.
- **Not the app's own path.** Each model answered as a Claude Code agent, about 34 questions per sitting, from exactly the prompts the app builds. `python -m evals.run api NAME` runs the real path, one question at a time. It has not been run yet.
- **The false quotes from memory are concentrated.** On the 10 questions about the 2026 changes: Haiku 2 of 6, Sonnet 8 of 19, Opus 9 of 26. On the other 30: 1 of 30, 2 of 65, 3 of 101.
- **The checker was corrected after measuring.** An outside review found that it accepted quotes cut in the middle of a word ("lawful" from "unlawful") and rejected some that included a point's letter. Both are fixed and tested. All saved answers were marked again: the results with the tool did not change, and the false quotes from memory fell from 4, 13 and 12 to 3, 10 and 12.
- **One run per model.** A second run could move any figure by one or two.
- **The marking is strict in places.** In t46 and t50, some answers marked wrong explain sensibly that a related rule exists. The two misses of Opus and Sonnet from memory, t01 and t10, name the right article with the wrong point or none. They count against both the first and second rows of the table.
- **One key is lenient.** For t09, the simplified quality system is only for small firms without partner or linked companies, and the marking does not ask for that condition.
- **Perfect scores mean the test has run out of hard questions**, not that the tool makes no mistakes.
