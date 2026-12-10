# CLAUDE.md

## Project
Take-home assignment using a made-up D2C coffee brand, "Daily Brew".
- Part B (mandatory): make the "Brew Buddy" assistant cheaper without making answers worse.
- Part C: "Where is my order?" tool for the support team.

## How to work with me
- I am a beginner. Use simple Python and explain each change.
- Do one small step at a time, show me how to run it, then wait.
- Say when you are unsure. Never invent results or numbers.

## Part B rules
- `/kb`: the 5 given entries (kb-001 to kb-005) plus 10-15 new ones on brewing, storage, caffeine, products, offers, orders.
- Build on the given `baseline.py`; don't throw it away. It sends the whole KB.
- `eval/questions.txt`: 15 questions, including 1-2 medical, 1 off-topic, 1 angry customer, 2 Hinglish, 1 the KB can't answer.
- `eval/expected.md`: one line per question on what a good answer contains.
- Cheaper version: retrieval (top 2-3 entries) and a no-LLM order-status handover. Record why.
- Results table, baseline vs. mine: avg input tokens, avg output tokens, est. cost per 1,000 questions (INR), avg latency (s), good answers out of 15. Show the cost formula.
- Take token counts from the provider's response. I mark good/bad by hand.
- Answer only from the KB. If unsure, offer the support team. Never give medical advice.

## Part C rules
- Start from the sample `orders.csv` and `tickets.csv` in the assignment; grow orders to about 1,000 rows with a script.
- Search by phone, order ID or AWB; show all of that customer's orders, newest first.
- For each open ticket: latest order plus a suggested reply by status (packed, shipped, delivered, returned), editable before sending.
- Flag: shipped more than 7 days ago and not delivered; customers with more than 1 open ticket.
- Command line or simple web page. Use SQLite with indexes.

## Do not
- Commit API keys or `.env`. Provide `.env.example`.
- Spend more than INR 200 in total on APIs.
- Change test questions or expected answers to improve results.

## Deliverables
`README.md` (run in under 5 minutes, results, next steps with another week, 1 lakh orders answer), `AI_NOTES.md` (3 AI mistakes with how caught and fixed, 1 decision of mine against the AI), `/ai-logs`, and a 5-minute video.
