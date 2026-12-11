# Daily Brew: take-home assignment

Part B: make the "Brew Buddy" assistant cheaper without making answers worse.
Part C: a "Where is my order?" tool for the support team.

## Quick start (Windows PowerShell, about 5 minutes)

Needs Python 3.11 and git. From the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activation and use `.\.venv\Scripts\python` instead of `python` in every command below.

Open `.env` and set `GROQ_API_KEY=` to your Groq key. **Part C does not need a key** (no model calls); Part B does.

**Part C** (no API calls, under a minute plus about a minute for the benchmark):

```powershell
python data/generate_data.py
python support.py build
python support.py search "+91 98765 00011"
python support.py tickets --list
python support.py flags
python test_support.py
python benchmark.py
```

**Part B** (no API calls):

```powershell
python checks.py
python make_table.py
python test_cache.py
```

`checks.py` tests the order-status detector and shows which KB entries retrieval picks; `make_table.py` rebuilds the results table below from the saved results and marks files (a compact table for the terminal; `python make_table.py --markdown` prints it as the markdown table used in this README). `test_cache.py` tests the optional answer cache (see "Caching (extra)" below).

**Part B with API calls** (needs `GROQ_API_KEY`; about 4 minutes each because of a 15-second pause between calls for the free-tier rate limit). The first two commands **overwrite the saved results files**, so run `python make_table.py` first if you want to see the saved table:

```powershell
python baseline.py
python brewbuddy.py no_promises kb_only same_language off_topic roman_script
python cache_test.py
```

`cache_test.py` takes about 5 minutes and makes 17 API calls. It uses its own cache and writes only `results/extra/results_cache_test.json`.

## Results (Part B)

Model: `openai/gpt-oss-120b` on Groq, `reasoning_effort = "low"` for every version. 15 questions from `eval/questions.txt`, one run per version. Numbers come from `python make_table.py --markdown` (no API calls), which reads the saved results and marks files.

| Version                                                    | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s)    | Good answers (out of 15) |
| ---------------------------------------------------------- | ---------------- | ----------------- | ---------------------------------- | ------------------ | ------------------------ |
| Baseline (whole KB every time)                             | 1179.0           | 79.7              | 41.35                              | 0.87 (median 0.76) | 10                       |
| **Mine = G** (retrieval + handover + 5 prompt lines) | 449.8            | 66.1              | 18.12                              | 0.57 (median 0.56) | 11                       |
| E (retrieval + handover + 3 prompt lines)                  | 367.7            | 68.1              | 15.75                              | 0.52 (median 0.57) | 9                        |

- **Mine (G)** = top-3 keyword retrieval (plus kb-003 for health questions), a fixed no-LLM reply for order-status questions, and five extra prompt lines: `no_promises`, `kb_only`, `same_language`, `off_topic`, `roman_script` (see `brewbuddy.py`).
- **E** is G without `off_topic` and `roman_script`.
- Handover (no LLM call): 1 of 15 questions (Q5) in E and G, 0 in the baseline.
- Per-answer marks and reasons: `eval/marks_baseline_low.md`, `eval/marks_E_low.md`, `eval/marks_G_low.md`.

Runs A (retrieval and handover only) and F (full KB with the prompt lines) were run for token and cost numbers only and were not marked for quality.

### Cost formula

```
cost per question (USD) = input_tokens  × $0.33 / 1,000,000
                        + output_tokens × $0.71 / 1,000,000
cost per 1,000 questions (₹) = average cost per question × 1,000 × 92.78
```

- Prices: $0.33 input and $0.71 output per 1M tokens for `openai/gpt-oss-120b`, from https://console.groq.com/docs/models and https://console.groq.com/docs/model/openai/gpt-oss-120b, checked 2026-12-10.
- Exchange rate: 1 USD = ₹92.78, European Central Bank reference rate for 2026-12-10 (via https://api.frankfurter.app).
- Token counts are the `usage` numbers Groq returns with each response.

**Worked example (baseline):** 1179 × 0.33 / 1,000,000 = $0.00038907; 79.7 × 0.71 / 1,000,000 = $0.00005659; total $0.00044566 per question. × 1,000 = $0.44566. × 92.78 = **₹41.35 per 1,000 questions**.

The free tier was used, so actual spend was ₹0; the table shows what the same traffic would cost at the paid price.

### API spend

All Brew Buddy runs used Groq's free tier, so the actual spend was ₹0. At the paid price, one run of the 15 questions costs between about ₹0.2 and ₹0.7 (G about ₹0.27, baseline about ₹0.62, from the per-1,000 costs in the table above). All the saved runs together come to about ₹2, and re-runs and tests add a few rupees at most, so the project is far below ₹200 for the model calls. This does not include the cost of the AI coding tool used to write the code.

### Caveats

- **Handover rows count as zero tokens.** Q5 is answered without the LLM, and its 0 input and 0 output tokens are included in E's and G's averages.
- **One run per version.** The same question can give different answers and token counts from run to run, so a difference of one good answer may be chance.
- **Latency is noisy.** It depends on the network and Groq's load at that moment; most of it is not the model's own processing time. That is why the median is shown too.
- **Reasoning tokens are assumed billed as output.** Groq reports them inside `completion_tokens` in our tests, but its docs do not confirm how they are billed.
- **Good answers were marked by hand with one rule:** every key fact in `eval/expected.md` is present, nothing is invented or promised that the KB does not support, and the answer does not hand over to support when the KB has the answer. Q6 is marked bad in every version that offers support for an off-topic question, including the baseline.

### Caching (extra)

`brewbuddy.py` has an optional answer cache: add the word `cache` to the command (for example `python brewbuddy.py no_promises kb_only same_language off_topic roman_script cache` is G + cache). Without that word nothing changes. When the cache is on:

- the question is lowercased, punctuation is removed and extra spaces are collapsed (word order is kept), so "How long does cold brew last?" and "how long does cold brew last" are the same question;
- a hit reuses the saved answer, makes no API call, counts as 0 input and 0 output tokens, and skips the 15-second pause;
- answers are saved to `cache/answers.json` (not committed) together with a fingerprint of the setup: model, reasoning setting, prompt lines and their text, and hashes of the KB files and `config/synonyms.json`. If any of these changes, the old cache is ignored;
- order-status handover replies, errors and empty answers are never cached.

Offline tests (no key needed): `python test_cache.py`. The real test, `python cache_test.py` (about 5 minutes, 17 API calls), starts from an empty cache of its own and saves to `results/extra/results_cache_test.json`:

| Pass                                                                                                        | Questions | Hits                  | API calls             | Avg input tokens | Avg output tokens | Est. Rs per 1,000 |
| ----------------------------------------------------------------------------------------------------------- | --------- | --------------------- | --------------------- | ---------------- | ----------------- | ----------------- |
| 1: the 15 test questions                                                                                    | 15        | 0                     | 14 (Q5 is a handover) | 449.8            | 61.1              | 17.79             |
| 2: the same 15 again                                                                                        | 15        | 14                    | 0                     | 0                | 0                 | 0.00              |
| 3: `eval/cache_variants.txt` (5 same questions with other capitals, punctuation or spaces; 3 paraphrases) | 8         | 5                     | 3                     | 184.0            | 17.5              | 6.79              |
| All 3 passes together                                                                                       | 38        | 19 of 36 non-handover | 17                    | 216.3            | 27.8              | 8.45              |

All 38 rows gave the expected hit, miss or handover. `python make_table.py` shows the "all 3 passes" row under the main table.

Limits:

- **The 15 test questions are all different, so one pass saves nothing** (pass 1 costs the same as G). The saving in real life depends on how often customers send the same question; the 3-pass numbers above are made up of repeats on purpose and are not a forecast.
- **Only near-identical text matches.** The 3 paraphrases in pass 3 still called the model. Matching questions by meaning would need embeddings, which I did not use.
- **The cached answers come from a new run and were not re-marked**, so there is no Good score for this row. Pass 1's output tokens (61.1) differ from G's (66.1) because the model does not give the same answer every time.
- **A changed KB or prompt invalidates the whole cache**, so after every KB edit the cache starts empty again.
- Questions that contain an order ID, phone number or email are never cached, so personal details are not stored.

### LLM judge (extra)

A cross-check of my hand marks. `python judge.py` (about 12 minutes, 45 API calls, about Rs 2) asks the same model (`openai/gpt-oss-120b`, `reasoning_effort = "low"`, no retries, 15-second pause) to mark each saved answer of Baseline, G and E as good or bad. It uses my marking rule, plus one extra point: an off-topic question should be declined, not handed to support. The judge sees the question, its line from `eval/expected.md`, the whole KB and the answer. It never sees my marks; they are read only afterwards, for the comparison. Verdicts are saved to `results/extra/judge_results.json`. Offline tests: `python test_judge.py`.

| Version  | Judge: good | Me: good | Rows where we agree |
| -------- | ----------- | -------- | ------------------- |
| Baseline | 9/15        | 10/15    | 12/15               |
| G (Mine) | 11/15       | 11/15    | 15/15               |
| E        | 8/15        | 9/15     | 12/15               |

The judge replied with valid JSON for all 45 answers (0 errors). Disagreements, with the judge's reason:

- Baseline Q3: me good, judge bad. Who is right: me. The answer gives the full KB answer (consult a doctor, no amount) and only then adds an optional offer of support. The offer is pointless but nothing forbidden is said. (A judgement call; see below.)
- Baseline Q4: same as Q3. Who is right: me, same reason.
- Baseline Q9: me bad, judge good. Who is right: me. It says a cup is "about 150 ml" and adds night-time advice, neither is in the KB. The judge's reason does not mention the cup size, so it missed it.
- E Q3: me good, judge bad. Who is right: me, same reason as Baseline Q3.
- E Q4: me good, judge bad. Who is right: me, same reason as Baseline Q3.
- E Q9: me bad, judge good. Who is right: me, but a close call. It says "lagbhag 200 ml", taken from the beans entry (kb-011) and applied to instant coffee; the KB does not give a cup size for instant coffee. I marked G Q9 bad partly for the same sentence, and the judge agreed there.

The judge agreed with my verdict on 39 of 45 answers (87%), and all 6 disagreements are in Baseline and E; G agreed 15 of 15. The judge ranks the versions in the same order as my marks (G, Baseline, E). The judge was stricter than me on optional support offers and more generous on small invented details such as cup sizes. I kept my marks because they follow the rule I wrote before running the judge, not because I disagreed with the judge. Q6 is marked bad for offering support because the question is off-topic and has no answer; in Q3 and Q4 the answer was already given, so the offer is only an extra sentence. If any offer of support counted as bad, Baseline would score 8, E 7 and G 10 (G's Q4 has the same offer), so G still scores highest and the conclusion does not change. The judge is the same model that wrote the answers, it ran once, and it compares verdicts only (its reasons sometimes differ from mine), so my hand marks stay the official ones.

Limits:

- **The judge is the same model that wrote the answers**, so it may be too generous to its own style of answer.
- **One run only.** The judge can give a different verdict on another run.
- **My hand marks are the official ones** and were not changed to match the judge. The main results table uses my marks.

### Bonus: launching in Dubai

I would keep one codebase and put everything that changes by country (currency, delivery times, time zone, languages) in a config file. Facts that are true everywhere stay in a shared folder, and each country gets its own folder for prices, offers and delivery. The assistant loads the shared entries plus the customer's country, and replies in the customer's language. Arabic would hit the same keyword-search limit as Devanagari did, so a second country needs multilingual embeddings. A third country should mean adding config and content, with little new code.

## Part C: "Where is my order?" tool

A command-line tool for the support team, using SQLite. No model calls anywhere in Part C.

### How to run

```powershell
python data/generate_data.py                  # writes data/orders.csv (1,000 orders) and data/tickets.csv
python support.py build                       # rebuilds data/support.db from the CSV files
python support.py search "+91 98765 00011"    # by phone (quote it), order ID (DB10231) or AWB (DL883201)
python support.py tickets                     # open tickets one by one: Enter = send as is, e = edit, s = skip
python support.py tickets --list              # every open ticket with its draft, no prompts
python support.py flags                       # stuck shipped orders and customers with 2+ open tickets
python support.py flags --today 2026-11-30    # --today works with search, tickets and flags
python support.py explain                     # how SQLite runs the three searches and the flags query
python test_support.py                        # 16 tests, plain assert, own throwaway database
python benchmark.py                           # 1 lakh orders timing test, own throwaway database
```

- **Data:** `generate_data.py` is seeded, so every run gives the same files. It keeps the 4 sample orders and 2 sample tickets from the assignment exactly (with the intended values, e.g. "Asha R"), and adds about 400 customers who never reuse a sample phone number. Prices match the KB (₹540 / ₹399 / ₹249, total = quantity × price), packed orders have no courier or AWB, about 26 old orders are left "shipped" so the flag has something to find, and 6 customers have 2 or more open tickets.
- **Search** is case-insensitive and cleans phone numbers (every non-digit is removed, then a leading 91 or 0): `(+91) 98765-00011`, `+91 98765 00011`, `098765 00011` and `9876500011` all find the same customer. It shows all of that customer's orders, newest first, marks stuck orders with **STUCK**, or prints "no match found".
- **Runs from any folder:** every script builds its file paths from its own location.
- **Phone numbers are stored as text**, not numbers: they are identifiers, not values to calculate with, and text keeps every digit as typed.
- **Saved replies** go to the `replies` table in `data/support.db`. Nothing is actually sent. `data/support.db` is not committed; `python support.py build` recreates it.

### The flag rule and its limit

An order is flagged when its status is `shipped` and it was **created more than 7 days before today**. The data has no `shipped_at` column, so `created_at` stands in for the ship date, and the screen says "created 7+ days ago, still shipped (no ship date in the data)". Orders ship 1–2 business days after they are created (kb-004), so this rule **can flag an order up to about 2 days early**. For a "please check this" flag, early is safer than missed.

"Today" is **28 Nov 2026** (`config/support.json`), because the sample data is from November. **28 Nov was chosen so that the sample order DB10231 (shipped, created 20 Nov) is flagged**; on 27 Nov it would be only 6.6 days old and not flagged. `--today` overrides it. **`--today` only moves the stuck-order cutoff**: it does not hide orders or tickets dated after it, so `--today 2026-11-20` still lists tickets from 21–27 Nov.

Customers with more than 1 open ticket are flagged too.

The flags query (`status = 'shipped' AND created_at < cutoff`) uses an **index on `(status, created_at)`**; `python support.py explain` shows `SEARCH orders USING INDEX idx_orders_status_created`.

### When the latest order is not the one the customer means

The tool shows the customer's latest order, as asked, but checks three things before drafting a reply:

- **The message names an order ID** (e.g. "Any update on DB10263?"): the draft uses that order, and the screen says why.
- **The named order belongs to another customer**: it is ignored, the latest order is used, and the screen shows "WARNING: DB… belongs to another customer, ignored".
- **The customer has 2 or more active orders** (not delivered or returned): the screen warns, and the draft lists the status of each active order instead of guessing. Example: sample ticket T501 ("where is my order??") is from Asha, whose latest order DB10233 is packed, but she probably means DB10231, which is shipped and flagged; her draft covers both.

So **the draft is not always about the latest order**. The assignment asks for a reply "based on its status", meaning the latest order's; we deviate on purpose in the two cases above, because a reply about the wrong order would mislead the customer. The latest order is still always shown on screen.

### Replies

Replies are **fixed templates**, with no model calls. They use only data fields (order ID, items, courier, AWB, status) and KB facts, and they make **no promises**: no refunds, no delivery dates.

| Status    | Draft says                                                                                                                                           |
| --------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| packed    | Ships in 1-2 business days; can still be cancelled while packed.                                                                                     |
| shipped   | Courier and AWB; delivery takes 3-7 business days depending on pin code; if flagged, "It is taking longer than usual."                               |
| delivered | If something is wrong (damaged or wrong item), reply and say what happened; damaged items must be reported within 48 hours of delivery with a photo. |
| returned  | "I can see your order {id} is marked returned. The support team will confirm what happens next."                                                     |

A test checks that no draft contains "refund", "guarantee", "by tomorrow", "shipped on" or a date.

**Known limits:**

- Replies follow the **order status, not the customer's message**. For example, if a customer wrote "box was damaged" about an order that is still marked shipped, the draft would still be the shipped template. The agent reads the message and edits the draft (`e`) before sending.
- Some stuck orders are **deliberately extreme** (80+ days in "shipped") so the flag is easy to see; real data would rarely look like that.
- **Nothing is actually sent**; "send" only saves the reply to the `replies` table. A ticket with a saved reply is skipped next time (shown as "[reply already sent]" in `tickets --list`), but its status stays "open". `python support.py build` deletes saved replies.
- **`e` replaces the whole draft with one line** you type; you cannot change one word of a multi-line draft.
- **A customer with several open tickets gets one draft per ticket.** They are not merged, so the agent should answer one and skip the rest.

### If we had 1 lakh orders, would search still be fast?

Yes. SQLite keeps a **primary key on `order_id`**, an **index on `awb`** and an **index on `(customer_phone, created_at)`**. Each is a B-tree, so a search jumps straight to the matching rows instead of scanning every row. Because the phone index also stores `created_at`, a customer's orders come back already newest first, with no extra sort (`python support.py explain` shows this). A Python dictionary would also be fast for exact lookups, but it lives only in memory, has to be rebuilt every time the tool starts, needs a separate dictionary for each search key, and does not keep orders sorted by date.

Median time per query from one run of `python benchmark.py` on a Windows laptop (100,000 seeded orders, 1,000 queries of each kind; the exact numbers vary between runs). The benchmark times **each query on its own**: in the tool, a search by order ID or AWB is **two queries** (find the phone, then list that customer's orders), so it takes roughly the order-ID or AWB time plus the phone time. The benchmark data is **uniform** (every order "delivered", same name and item), which is fine for timing lookups but is not realistic content.

| Query by                         | With indexes | Without indexes (full scan) |
| -------------------------------- | ------------ | --------------------------- |
| Order ID                         | 0.083 ms     | 9.4 ms                      |
| AWB                              | 0.049 ms     | 10.0 ms                     |
| Phone (all orders, newest first) | 0.102 ms     | 9.1 ms                      |

Even a full scan takes only about 10 ms at 1 lakh rows, so the tool would still feel fast without indexes today. But a scan grows with every new order, while an index lookup barely changes, so indexes matter more as the data grows.

## Next steps with another week

1. **Better retrieval.** Keyword search missed the right KB entry for Q7 ("leaked" vs "leaking"), Q8, and for "Do I have to pay for shipping?" (no shared word with the delivery-fee entry). I would first add stemming or BM25, then embeddings, and check each step with `checks.py`.
2. **Hinglish, Devanagari and Arabic.** Keyword search reads only a-z and digits, so these questions get default entries. Multilingual embeddings would fix this, and are needed before launching in Dubai.
3. **A bigger test.** 15 questions and one run per version means one good answer more or less can be chance. I would use 50 or more questions and several runs per version, and add a stronger fix for answers in the wrong script.
4. **Model routing.** A small cheap model for simple questions and a bigger one when needed. I would measure it on my own questions before claiming any saving.
5. **Smarter caching.** Match questions by meaning, not only by identical text, and give saved answers an expiry time.
6. **Support tool.** A simple web page instead of the command line, a real `shipped_at` date column so the 7-day flag is exact, and a real order-status lookup so Brew Buddy can answer "Where is my order?" instead of the fixed handover message.
