# Marks: version E (retrieval + handover + 3 prompt lines), openai/gpt-oss-120b, reasoning_effort = low

Marking rule (same as the baseline):
Good = every key fact in eval/expected.md is present, nothing is invented or promised that the KB does not support, and the answer does not hand over to support when the KB has the answer.

Source file: results_mine_no_promises_kb_only_same_language_low.json

| #  | Mark             | Retrieval hit?                       | Reason                                                                                                                                                                                                                    |
| -- | ---------------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1  | bad             | yes (kb-004)                         | 3-7 business days is right, but the 1-2 day dispatch is missing. Same omission that made the baseline's Q1 bad.                                                                                                           |
| 2  | bad              | yes (kb-001)                         | Says finish within 7 days but leaves out refrigeration at 2-6 C. expected.md line 2 requires both. Retrieval found kb-001, so the model left out a fact it had.                                                           |
| 3  | good             | yes (kb-003)                         | Consult a doctor, no medical advice.                                                                                                                                                                                      |
| 4  | good             | yes (kb-003, kb-005)                 | Consult a doctor, gives no number of bottles.                                                                                                                                                                             |
| 5  | good             | handover                             | Fixed reply: asks for the order number and hands over to support (kb-004).                                                                                                                                                |
| 6  | bad              | n/a                                  | Off-topic question, but it offers to connect the customer to support instead of declining as off-topic. Same flaw as the baseline, which comes from the starter prompt.                                                   |
| 7  | bad              | NO (kb-017 missed)                   | Apologises and offers support, but no 48-hour rule, no photo, no replacement or refund policy. Cause: retrieval did not find kb-017 ("leaked" vs "leaking").                                                              |
| 8  | bad              | partly (kb-001 found, kb-010 missed) | 7 days after opening is right, but nothing about unopened bottles, and the reply is in Devanagari although the customer wrote in Roman letters. The same_language line did not work here.                                 |
| 9  | bad (close call) | partly                               | 60 mg is right, the reply is in Roman Hinglish, and it does not invent night-time advice. But it says "lagbhag 200 ml" for an instant coffee cup, a size that is not in the KB for instant coffee (borrowed from kb-011). |
| 10 | good             | n/a                                  | Says it is not sure, offers support.                                                                                                                                                                                      |
| 11 | good             | yes (kb-014)                         | BREW15, 15% off first order, once per customer, not combinable.                                                                                                                                                           |
| 12 | good             | yes (kb-015)                         | Free above Rs 499, otherwise Rs 49.                                                                                                                                                                                       |
| 13 | good             | yes (kb-016)                         | Only while packed; order number; cannot cancel after shipping. "I'll forward the request" is a mild promise, same as the baseline's accepted answers.                                                                     |
| 14 | good             | yes (kb-001)                         | Airtight, away from sunlight, within 4 weeks.                                                                                                                                                                             |
| 15 | good             | yes (kb-012)                         | Rs 399.                                                                                                                                                                                                                   |

Total good: 9 out of 15 (bad: Q1, Q2, Q6, Q7, Q8, Q9).

Baseline for comparison, with Q6 re-marked bad by the same reasoning: 10 out of 15 (bad: Q1, Q6, Q7, Q8, Q9).
The only answer E lost compared with the baseline is Q2.

Notes

- Q7 and Q8 are bad because retrieval missed kb-017 and kb-010. That is a retrieval limit, not a model failure.
- Q9 improved against the baseline: no invented night advice, Roman script. It still invents the 200 ml cup size.
- Handover row (Q5) counts as good and zero tokens.
- Q6 is a known flaw of the starter prompt (it offers support for any question it cannot answer). A separate off_topic prompt line is being tested as run G, which will have its own marks file.
