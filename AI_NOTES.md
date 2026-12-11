
# AI_NOTES

I used two AI tools: Claude Code (to write the code and run it) . The full sessions are in `ai-logs/`:

- `claude-code-full-session.md`: the whole Claude Code session (setup, baseline, retrieval, results table, Part C)

## Where the AI got something wrong or sub-optimal

### 1. Trusting a model list instead of a real call (Step 3)

- **What the AI did:** Claude Code recorded in this file that `gemini-2.5-flash` "can still be called", because the model still appeared in the API's model list and only lacked a price on the pricing page.
- **How I caught it:** I asked Claude Code for one real test call per model instead of relying on the list. The call returned `404 NOT_FOUND: This model models/gemini-2.5-flash is no longer available to new users.`
- **How it was fixed:** The note was corrected. Lesson: a model appearing in a list does not prove it can be called, and model names and prices go stale, so each one is checked against the provider's page with a date.
- **Log:** `ai-logs/claude-code-full-session.md`

### 2. A draft mark that was too lenient (Part B, marking)

- **What the AI did:** I asked the planning chat to draft marks for the baseline. It marked Q6 ("Who won the IPL?") good, although `expected.md` says a good answer politely declines as off-topic, and the model had instead offered to connect the customer to the support team.
- **How I caught it:** I read the raw answer in the results file. A support offer for a sports question made no sense, and it broke the rule I had set for marking.
- **How it was fixed:** Q6 is now bad in the baseline (the total went from 11 to 10 out of 15) and in E and G, so the same behaviour gets the same mark in every version.



### 3. A guess about a failure that did not happen (Part B, run E)

- **What the AI did:** While reviewing run E, the planning chat said Q9 might also reply in Devanagari, as Q8 had.
- **How I caught it:** I opened the Q9 answer in the results file. It was in Roman Hinglish ("Ek cup ... kareeb 60 mg caffeine hota hai").
- **How it was fixed:** The AI withdrew the claim. The README now says the `same_language` line worked on Q9 and failed on Q8, so it is inconsistent, not broken, and one run per question cannot say how often it fails.



### 4. Part C reviews: problems found in the AI's plan and output (Part C)

- **What the AI did:**
  - The plan said to copy the sample rows "character for character". The PDF's line wraps split "Asha R", "Rohit K", "Meera S" and the T502 message, so this would have copied the breaks into the data.
  - The plan and screen wording said DB10231 was "shipped 20 Nov", but the data only has `created_at`, not a ship date.
  - A draft reply for T548 said "You have 2 active orders:" above three bullets, because the delivered latest order was listed with the two shipped ones.
  - When a ticket named an order ID, nothing showed that the order belonged to the same customer, so another customer's courier and AWB could end up in a draft.
- **How I caught it:** I checked the plan against the PDF, and the stage 2 output line by line, with the planning chat.
- **How it was fixed:** The sample rows use the intended values, and a test checks them. The screen says "created 7+ days ago, still shipped (no ship date in the data)". The "N active orders" heading is used only when the bullets are exactly those orders. A named order that belongs to another customer, or does not exist, is ignored with a warning, and a test covers it.
- **Log:** `ai-logs/claude-code-full-session.md`

## Minor slips (all caught before they affected results)

- **Typo in a test question (Step 2).** Claude Code wrote question 15 as "How much does the 250g coffee beans pack costs?" instead of the approved "cost". Caught by Claude Code itself, re-reading the file right after writing it and before any code used it. Fixed immediately. Log: claude-code-full-session.md.
- **Stopword list close to my test questions (Step 4).** Claude Code's first stopword list for retrieval included words such as "okay", "get", "use", "long", "much" and "many". Because it already knew my 15 questions, this could have tuned retrieval to the test. Caught by Claude Code itself before anything ran, and replaced with standard filler words. Log: claude-code-full-session.md.
- **Expected answers written before seeing the knowledge base (planning).** The planning chat described what good answers to Q7 and Q8 should say before it had seen the knowledge base entries. After I shared them, it corrected itself: Q7's policy is in kb-017, and the unopened cold brew case is in kb-010. Log: session-00-planning-chat.md.
- **Bugs in throwaway check scripts (Steps 2 and 3).** (1) A check used a backslash inside an f-string's `{}`, which Python 3.11 does not allow (`SyntaxError`). (2) A test wrapper replaced `create` and then called `with_raw_response.create`, which calls `create` internally, so it called itself forever (`RecursionError`). It crashed before any request was sent, so no API call or quota was used. Both were caught by the error output and fixed by rewriting the check. Log: claude-code-full-session.md.
- **Rounding in the README's worked cost example (Step 5).** The first example used values rounded to 3 decimals ($0.446 per 1,000 questions), which gives ₹41.38 instead of the table's ₹41.35. Claude Code caught it by re-checking the arithmetic before committing, and fixed it by showing more decimals ($0.44566 x 92.78 = ₹41.35). Log: claude-code-full-session.md.
- **Unrealistic ticket dates in the generated data (Part C, stage 2).** The first `generate_data.py` timed each ticket after the order it mentioned, not after the customer's latest order. Ticket T509 was dated 4 Oct, but the tool showed the customer's "latest order" as one created 23 Oct, and some tickets had been "open" since early September. Claude Code caught it by reading the `tickets --list` output before showing it. Fixed: every ticket now comes after the customer's latest order, and open tickets are from the last 7 days before 28 Nov. A check confirmed zero tickets break either rule, and `orders.csv` did not change. Log: claude-code-full-session.md.
- **Test cleanup crashed on Windows (Part C, stage 3).** The first `test_support.py` opened a new database connection in every test and never closed them, so deleting the test database at the end failed with `PermissionError: [WinError 32]` even though all 11 tests had passed. Caught by the error output and fixed with one shared connection that is closed before the file is deleted. Log: claude-code-full-session.md.

## Provider switch: Gemini to Groq (Step 3, 2026-12-10)

My decision (see the first decision section below for why I did not wait); the planning chat then suggested Groq when I asked which other APIs were free. Gemini was too slow and unreliable to measure fairly. Errors seen, one call each, no retries, same test question with the full knowledge base:

- `gemini-3.8-flash` (the model first chosen): `503 UNAVAILABLE`, twice: "This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later."
- `gemini-3.1-flash-lite`: the same `503 UNAVAILABLE`.
- `gemini-2.5-flash`: `404 NOT_FOUND` (see entry 1).
- `gemini-3.6-flash`: worked, but took 101.02 s and then 157.69 s for a one-sentence answer. Latency that high would measure Google's load, not my code.

`call_llm()` now uses Groq's OpenAI-compatible API. While doing this, Claude Code noticed that the `openai` library retries failed calls 2 times by default (`max_retries=2`), which would hide retries inside the latency numbers, so it is set to `max_retries=0`.

The first Groq model tried, `llama-3.3-70b-versatile`, was not in my key's model list, and one real test call returned `404 model_not_found: The model 'llama-3.3-70b-versatile' does not exist or you do not have access to it.` Its price is also listed as "ContactSales" on Groq's models page. I then used `openai/gpt-oss-120b` ($0.33 input and $0.71 output per million tokens, checked 2026-12-10), with `reasoning_effort` fixed at `low` for the baseline and every version, and a 15 s pause between calls (outside the timer) to stay inside my key's 8,000 tokens-per-minute limit.

## A decision I made against the AI's suggestion

- **What the AI suggested:** When `gemini-3.8-flash` returned `503 UNAVAILABLE` twice, Claude Code recommended waiting and retrying later, about 20-30 minutes, with no code changes. The planning chat agreed ("wait and retry later", and try again the next morning if it still failed).
- **What I did instead:** I did not wait. I had tried Google a few days earlier and got an error then too, so I did not think this was a short spike. I asked for one real call on each other Gemini model, and when that showed only one model worked (at 101 s and 158 s), I asked which other free APIs existed and moved the project to Groq.
- **Why:** A project with a 5-day deadline could not afford to depend on a service that had failed me twice, and I needed latency numbers that measured my code, not Google's queue.
- **What happened:** The first call on Groq's `openai/gpt-oss-120b` took 0.66 s, and the 15-question baseline ran with no errors (average latency 0.87 s). The cost was extra work: `llama-3.3-70b-versatile` was not available to my key and had no public price, so I had to pick another model, check its price, and set `reasoning_effort` and a 15 s pause for Groq's 8,000 tokens-per-minute limit. None of the Gemini runs are in the results table. I cannot know whether waiting would have fixed Gemini, because I did not test that.
- **Log:** `ai-logs/claude-code-full-session.md` (the 503 and the recommendation to wait), 

## Another decision against the AI's suggestion: running the off-topic fix as run G

- **What the AI suggested:** After I said I wanted only version E, the planning chat suggested not building the off-topic fix: leave it as a known issue in the README, with the fix listed under next steps, and finish Part C first.
- **What I did instead:** I asked for two extra prompt lines, `off_topic` and `roman_script`, and ran them as a separate, labelled run, G. E's results and marks stayed unchanged.
- **Why:** The IPL answer offered the support team for a sports question, and Q8 replied in Devanagari to a Roman-script question. I wanted the answers to be "correct and to the point", not only cheaper.
- **What happened:** G scored 11 of 15 against 9 for E and 10 for the baseline. Q6 is fixed (it declines politely) and Q8 now replies in Roman letters. Q9 got worse (invented "200 ml" and night-time advice), Q2 flipped from bad to good with nothing aimed at it, which is probably noise, and Q7 and Q8 are still wrong because retrieval misses kb-017 and kb-010. The two extra lines raised the cost from ₹15.75 to ₹18.12 per 1,000 questions. With one run per version, only the Q6 and Q8 script changes are clearly because of the new lines.
