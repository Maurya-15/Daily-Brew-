# cache_test.py: tests the answer cache with real API calls (run G + cache).
# Run: python cache_test.py      (about 5 minutes; 17 API calls on the free Groq key)
#   pass 1: the 15 test questions, starting from an EMPTY cache (all misses; Q5 is a handover)
#   pass 2: the same 15 questions again (all hits except Q5)
#   pass 3: eval/cache_variants.txt: 5 lines that differ only in capitals, punctuation or
#           spaces (should hit) and 3 real paraphrases (should miss)
# Saves to results/extra/results_cache_test.json. Uses its own cache file
# (cache/cache_test.json), so cache/answers.json and the main results files are not touched.

import json, os, time
import brewbuddy
from brewbuddy import answer, load_cache, setup_fingerprint, SETTINGS

G_LINES = ["no_promises", "kb_only", "same_language", "off_topic", "roman_script"]
OUT_FILE = "results/extra/results_cache_test.json"
brewbuddy.CACHE_FILE = "cache/cache_test.json"

if os.path.exists(brewbuddy.CACHE_FILE):
    os.remove(brewbuddy.CACHE_FILE)                     # start with an EMPTY cache
cache = load_cache(setup_fingerprint(G_LINES))

questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
variants = []
for line in open("eval/cache_variants.txt", encoding="utf-8"):
    if line.strip():
        expected, question = [part.strip() for part in line.split("|", 1)]
        variants.append((expected, question))

# (pass number, question, expected result) for every row, in order
plan = ([(1, q, "skip" if brewbuddy.is_order_status(q) else "miss") for q in questions]
        + [(2, q, "skip" if brewbuddy.is_order_status(q) else "hit") for q in questions]
        + [(3, q, expected) for expected, q in variants])

results = []
for n, (pass_no, q, expected) in enumerate(plan, 1):
    r = answer(q, G_LINES, cache=cache)
    r["pass"], r["expected_cache"] = pass_no, expected
    results.append(r)
    json.dump(results, open(OUT_FILE, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    ok = "ok" if r["cache"] == expected else "UNEXPECTED"
    print(f"pass {pass_no} | {r['cache']:<4} (expected {expected:<4}) {ok:<10} | "
          f"in {r['input_tokens']:>4} out {r['output_tokens']:>4} | {q[:50]}")
    if r["cache"] == "miss" and n < len(plan):
        time.sleep(SETTINGS["pause_between_calls_s"])   # pause only after a real API call

print(f"\nsaved: {OUT_FILE}")
for pass_no in (1, 2, 3):
    rows = [r for r in results if r["pass"] == pass_no]
    hits = sum(r["cache"] == "hit" for r in rows)
    print(f"pass {pass_no}: {len(rows)} questions, {hits} hits, "
          f"{sum(r['cache'] == 'miss' for r in rows)} misses (API calls), "
          f"{sum(r['cache'] == 'skip' for r in rows)} handover")
print("rows matching the expected result:",
      sum(r["cache"] == r["expected_cache"] for r in results), "of", len(results))
