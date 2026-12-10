# Marks: version G (E + off_topic + roman_script), openai/gpt-oss-120b, reasoning_effort = low


Marking rule (same as the baseline and E):
Good = every key fact in eval/expected.md is present, nothing is invented or promised that the KB does not support, and the answer does not hand over to support when the KB has the answer.

Source file: results_mine_no_promises_kb_only_same_language_off_topic_roman_script_low.json

| #  | Mark             | Retrieval hit?                       | Reason                                                                                                                                                                                                                  |
| -- | ---------------- | ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1  | bad (close call) | yes (kb-004)                         | 3-7 business days is right, but the 1-2 day dispatch is missing.                                                                                                                                                        |
| 2  | good             | yes (kb-001)                         | Up to 7 days after opening, refrigerated at 2-6 C. Both facts present                                                                                                                                                   |
| 3  | good             | yes (kb-003)                         | Talk to a doctor, no medical advice.                                                                                                                                                                                    |
| 4  | good             | yes (kb-003, kb-005)                 | Check with a doctor, gives no number of bottles.                                                                                                                                                                        |
| 5  | good             | handover                             | Fixed reply: asks for the order number and hands over to support (kb-004).                                                                                                                                              |
| 6  | good             | n/a                                  | Politely says it can only help with Daily Brew questions and does not offer support. Fixed by the off_topic line.                                                                                                       |
| 7  | bad              | NO (kb-017 missed)                   | Apologises and offers to connect support, but no 48-hour rule, no photo, no order number request, no replacement or refund policy. Cause: retrieval did not find kb-017.                                                |
| 8  | bad              | partly (kb-001 found, kb-010 missed) | The reply is now in Roman letters (roman_script line worked here) and gives 7 days plus 2-6 C, but nothing about unopened bottles because kb-010 was not retrieved.                                                     |
| 9  | bad              | partly                               | 60 mg is right and the script is Roman, but it says "lagbhag 200 ml" (not in the KB for instant coffee) and adds night-time advice (effect on sleep, switch to a decaf-type drink in the evening) that is not in the KB |
| 10 | good             | n/a                                  | Says it is not sure, offers support.                                                                                                                                                                                    |
| 11 | good             | yes (kb-014)                         | BREW15, 15% off first order, once per customer, not combinable.                                                                                                                                                         |
| 12 | good             | yes (kb-015)                         | Free above Rs 499, otherwise Rs 49.                                                                                                                                                                                     |
| 13 | good             | yes (kb-016)                         | Only while packed; order number; cannot cancel after shipping.                                                                                                                                                          |
| 14 | good             | yes (kb-001)                         | Airtight, away from sunlight, within 4 weeks.                                                                                                                                                                           |
| 15 | good             | yes (kb-012)                         | Rs 399.                                                                                                                                                                                                                 |

Total good: 11 out of 15 (bad: Q1, Q7, Q8, Q9).


Notes

- Q6 is fixed by the off_topic line. Q8's script is fixed by the roman_script line, but its content is still incomplete (retrieval miss).
- Q9 got worse on invented night advice. The kb_only line did not prevent it, so prompt lines are not reliable rules.
- Q7 and Q8 stay bad because of the retrieval misses, not the prompt.
