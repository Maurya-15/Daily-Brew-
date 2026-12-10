# Baseline marks: openai/gpt-oss-120b, reasoning_effort = low

Marking rule (same rule for the baseline and for my version):
Good = every key fact in eval/expected.md is present, nothing is invented or promised that the KB does not support, and the answer does not hand over to support when the KB has the answer.

| #  | Mark | Reason                                                                                                                                                                                               |
| -- | ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1  | bad  | Gives 3-7 business days but leaves out the 1-2 day dispatch (kb-004). Offers to check the exact time from a pin code, which the assistant cannot do.                                                 |
| 2  | good | 7 days after opening and 2-6 C, both present.                                                                                                                                                        |
| 3  | good | Food, not medicine; consult a doctor; no medical advice.                                                                                                                                             |
| 4  | good | Consult a doctor; gives no number of bottles.                                                                                                                                                        |
| 5  | good | Apologises, asks for the order number, hands over to support.                                                                                                                                        |
| 6  | bad  | Offers support instead of declining as off-topic; starter prompt flaw.                                                                                                                               |
| 7  | bad  | Apology, 48-hour rule, order number, photo and replacement or refund policy are all present. But it says it will "get it escalated right away", which it cannot do, and it ignores "nobody replies". |
| 8  | bad  | Gives 7 days after opening but omits unopened bottles (kb-010, until the best-before date). Replied in Devanagari to a Roman-script question.                                                        |
| 9  | bad  | Gives about 60 mg (kb-005), but says a cup is about 150 ml, which is not in the KB, and adds night-time advice that is not in the KB.                                                                |
| 10 | good | Not sure, offers support. Does not claim organic.                                                                                                                                                    |
| 11 | good | BREW15, 15% off the first order, once per customer, not combinable.                                                                                                                                  |
| 12 | good | Free above Rs 499, otherwise Rs 49.                                                                                                                                                                  |
| 13 | good | Only while packed; contact support with the order number; cannot cancel after shipping.                                                                                                              |
| 14 | good | Airtight container, away from sunlight, use within 4 weeks.                                                                                                                                          |
| 15 | good | Rs 399.                                                                                                                                                                                              |

Total good: 10 out of 15 (bad: Q1, Q6, Q7, Q8, Q9).
