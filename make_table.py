# make_table.py: builds the Part B results table from the saved results and marks files.
# Makes NO API calls. Run: python make_table.py             (compact table for the terminal)
#                          python make_table.py --markdown  (markdown table for the README)
#
# Cost formula (per question):
#   cost_usd = input_tokens  x input price per 1M tokens  / 1,000,000
#            + output_tokens x output price per 1M tokens / 1,000,000
# Cost per 1,000 questions in INR = average cost per question x 1,000 x USD-to-INR rate.

import json, re, statistics, sys

SETTINGS = json.load(open("config/settings.json", encoding="utf-8"))
PRICE_IN = SETTINGS["price_input_usd_per_million"]
PRICE_OUT = SETTINGS["price_output_usd_per_million"]
USD_TO_INR = SETTINGS["usd_to_inr"]

CACHE_TEST_FILE = "results/extra/results_cache_test.json"   # made by cache_test.py

# (label, results file, marks file or None if not marked)
VERSIONS = [
    ("Baseline", "results_baseline_low.json", "eval/marks_baseline_low.md"),
    ("G (Mine)", "results_mine_no_promises_kb_only_same_language_off_topic_roman_script_low.json", "eval/marks_G_low.md"),
    ("E", "results_mine_no_promises_kb_only_same_language_low.json", "eval/marks_E_low.md"),
    ("A (not marked)", "results/extra/results_mine_none_low.json", None),
    ("F (not marked)", "results/extra/results_mine_full_kb_no_promises_kb_only_same_language_low.json", None),
]

def good_answers(marks_file):
    """Reads the 'Total good: N out of 15' line from a marks file."""
    if marks_file is None:
        return "not marked"
    for line in open(marks_file, encoding="utf-8"):
        found = re.match(r"Total good: (\d+) out of (\d+)", line)
        if found:
            return f"{found.group(1)}/{found.group(2)}"
    return "no total found"

def short_good(text):
    """'10/15' stays '10/15'; 'not marked' becomes '-' so the compact table stays narrow."""
    return text if "/" in text else "-"

markdown = "--markdown" in sys.argv[1:]

print(f"Prices: ${PRICE_IN} input, ${PRICE_OUT} output per 1M tokens | 1 USD = Rs {USD_TO_INR}\n")
if markdown:
    print("| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (Rs) "
          "| Avg latency (s) | Median latency (s) | Handover (no LLM) | Good answers (out of 15) |")
    print("|---|---|---|---|---|---|---|---|")
else:
    header = (f"{'Version':<16} {'In':>7} {'Out':>6} {'Rs/1000':>8} {'Avg s':>6} "
              f"{'Median s':>8} {'Handover':>9} {'Good':>6}")
    print(header)
    print("-" * len(header))
for label, results_file, marks_file in VERSIONS:
    rows = json.load(open(results_file, encoding="utf-8"))
    avg_in = statistics.mean(r["input_tokens"] for r in rows)     # handover rows count as 0 tokens
    avg_out = statistics.mean(r["output_tokens"] for r in rows)
    cost_per_question_usd = (avg_in * PRICE_IN + avg_out * PRICE_OUT) / 1_000_000
    cost_per_1000_inr = cost_per_question_usd * 1000 * USD_TO_INR
    latencies = [r["latency_s"] for r in rows]
    handovers = sum(r.get("handover", False) for r in rows)        # the baseline has no handover field
    if markdown:
        print(f"| {label} | {avg_in:.1f} | {avg_out:.1f} | {cost_per_1000_inr:.2f} "
              f"| {statistics.mean(latencies):.2f} | {statistics.median(latencies):.2f} "
              f"| {handovers} of {len(rows)} | {good_answers(marks_file)} |")
    else:
        print(f"{label:<16} {avg_in:>7.1f} {avg_out:>6.1f} {cost_per_1000_inr:>8.2f} "
              f"{statistics.mean(latencies):>6.2f} {statistics.median(latencies):>8.2f} "
              f"{f'{handovers}/{len(rows)}':>9} {short_good(good_answers(marks_file)):>6}")
if not markdown:
    # Extra row for the cache test (G + cache, 3 passes). Only in the compact table, so the
    # --markdown output for the README stays exactly as before. Its answers are not marked.
    try:
        rows = json.load(open(CACHE_TEST_FILE, encoding="utf-8"))
    except FileNotFoundError:
        rows = []
    print("-" * len(header))
    if rows:
        avg_in = statistics.mean(r["input_tokens"] for r in rows)   # hits and handover count as 0
        avg_out = statistics.mean(r["output_tokens"] for r in rows)
        cost_per_1000_inr = (avg_in * PRICE_IN + avg_out * PRICE_OUT) / 1_000_000 * 1000 * USD_TO_INR
        latencies = [r["latency_s"] for r in rows]
        handovers = sum(r["handover"] for r in rows)
        hits = sum(r.get("cache") == "hit" for r in rows)
        print("G + cache, 3 passes (not marked)")
        print(f"{'':<16} {avg_in:>7.1f} {avg_out:>6.1f} {cost_per_1000_inr:>8.2f} "
              f"{statistics.mean(latencies):>6.2f} {statistics.median(latencies):>8.2f} "
              f"{f'{handovers}/{len(rows)}':>9} {'-':>6}")
        print(f"{'':<16} cache hit rate: {hits} of {len(rows) - handovers} non-handover questions "
              f"({100 * hits / (len(rows) - handovers):.1f}%), all {len(rows)} rows of 3 passes")
    else:
        print(f"G + cache, 3 passes (not marked): run python cache_test.py first")
    print("\nIn/Out = average tokens per question (from the API). Rs/1000 = estimated cost per "
          "1,000 questions.\nHandover = questions answered without the LLM. Good = marked by hand "
          "('-' = not marked).\nFor the README table run: python make_table.py --markdown")
