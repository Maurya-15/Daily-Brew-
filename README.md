# Daily Brew: take-home assignment

Part B: make the "Brew Buddy" assistant cheaper without making answers worse.
Part C: a "Where is my order?" tool for the support team.

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Then open `.env` and put your Groq API key in it.

_How to run each part, the results table and next steps will be added as they are built._

## Results (Part B)

Model: `openai/gpt-oss-120b` on Groq, `reasoning_effort = "low"` for every version. 15 questions from `eval/questions.txt`, one run per version. Numbers come from `python make_table.py` (no API calls), which reads the saved results and marks files.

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

### Caveats

- **Handover rows count as zero tokens.** Q5 is answered without the LLM, and its 0 input and 0 output tokens are included in E's and G's averages.
- **One run per version.** The same question can give different answers and token counts from run to run, so a difference of one good answer may be chance.
- **Latency is noisy.** It depends on the network and Groq's load at that moment; most of it is not the model's own processing time. That is why the median is shown too.
- **Reasoning tokens are assumed billed as output.** Groq reports them inside `completion_tokens` in our tests, but its docs do not confirm how they are billed.
- **Good answers were marked by hand with one rule:** every key fact in `eval/expected.md` is present, nothing is invented or promised that the KB does not support, and the answer does not hand over to support when the KB has the answer. Q6 is marked bad in every version that offers support for an off-topic question, including the baseline.

### Bonus: launching in Dubai

 I would keep one codebase and put everything that changes by country (currency, delivery times, time zone, languages) in a config file. Facts that are true everywhere stay in a shared folder, and each country gets its own folder for prices, offers and delivery. The assistant loads the shared entries plus the customer's country, and replies in the customer's language. Arabic would hit the same keyword-search limit as Devanagari did, so a second country needs multilingual embeddings. A third country should mean adding config and content, with little new code.
