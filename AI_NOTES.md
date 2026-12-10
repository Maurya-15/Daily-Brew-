# AI_NOTES

## Places where the AI got something wrong or sub-optimal

_Filled in as they happen: what went wrong, how it was caught, how it was fixed._

- **Typo in a test question (Step 2, minor).** The AI wrote question 15 as "How much does the 250g coffee beans pack costs?" instead of the approved "cost". Caught by the AI itself, re-reading the file right after writing it and before any code used it. Fixed immediately. Lesson: check generated files against the approved plan word for word, because the test questions are frozen once committed.
- **Outdated model suggestion (Step 1 plan).** The AI suggested `gemini-2.5-flash` from memory. When it checked Google's pricing page before planning Step 3 (on 2026-12-10), that model was no longer on the pricing page; the current Flash models are the 3.x ones. Caught because the plan said to verify prices and models on the provider's page instead of trusting memory. Fixed by choosing the model from the live pricing page. Lesson: model names and prices go stale quickly; always check the source and record the date.
- **Trusting the model list (Step 3).** Because `gemini-2.5-flash` still appeared in the API's model list, the AI wrote here that "the API still accepts it". A real test call returned `404 NOT_FOUND: This model models/gemini-2.5-flash is no longer available to new users.` Caught because I asked for one real test call per model instead of trusting the list. Fixed by correcting this note. Lesson: a model appearing in a list does not prove you can call it.
- **Bugs in the AI's throwaway check scripts (minor, no effect on project code or results).** (1) Step 2: a check used a backslash inside an f-string's `{}`, which Python 3.11 does not allow (`SyntaxError`). (2) Step 3: a test wrapper replaced `create` and then called `with_raw_response.create`, which calls `create` internally, so it called itself forever (`RecursionError`); it crashed before any request was sent, so no API call or quota was used. Both caught by the error output and fixed by rewriting the check.
- **Rounding in the README's worked cost example (Step 5, minor).** The AI first wrote the example with values rounded to 3 decimals ($0.446 per 1,000 questions), which gives ₹41.38, not the table's ₹41.35. Caught by the AI re-checking the arithmetic before committing; fixed by showing more decimals ($0.44566 × 92.78 = ₹41.35).

## Provider switch: Gemini to Groq (Step 3, 2026-12-10)

My decision. Gemini was too slow and unreliable to measure fairly. Errors seen, one call each, no retries, same test question with the full KB:

- `gemini-3.8-flash` (the chosen model): `503 UNAVAILABLE`, twice: "This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later."
- `gemini-3.1-flash-lite`: the same `503 UNAVAILABLE`.
- `gemini-2.5-flash`: `404 NOT_FOUND` (see above).
- `gemini-3.6-flash`: worked, but took 101.02 s and then 157.69 s for a one-sentence answer. Latency that high would measure Google's load, not our code.

Switched `call_llm()` to Groq's OpenAI-compatible API. While doing so the AI noticed that the `openai` library retries failed calls 2 times by default (`max_retries=2`), which would hide retries inside the latency numbers; it is set to `max_retries=0`.

First Groq model tried: `llama-3.3-70b-versatile`. It was not in the key's model list, and one real test call returned `404 model_not_found: The model 'llama-3.3-70b-versatile' does not exist or you do not have access to it.` Groq's models page lists its price as "ContactSales" (no public price).

## A decision I made against the AI's suggestion

_To be filled in._
