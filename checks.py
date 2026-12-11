# checks.py: offline checks for brewbuddy.py. Makes NO API calls (costs nothing).
#   1. Handover detector on eval/handover_tests.txt (extra questions, not the 15 test ones)
#      and on the 15 test questions.
#   2. Retrieval check: which KB entries each test question retrieves, compared with
#      the KB ids written at the end of each line in eval/expected.md.
# Run: python checks.py

import re, textwrap
from brewbuddy import is_order_status, retrieve, translate_hinglish, words

print("=== 1. Handover detector: extra test questions ===")
passed = 0
lines = [l.strip() for l in open("eval/handover_tests.txt", encoding="utf-8") if l.strip()]
for line in lines:
    expected, question = [part.strip() for part in line.split("|", 1)]
    got = "handover" if is_order_status(question) else "no"
    ok = got == expected
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  expected={expected:<8} got={got:<8} {question}")
print(f"{passed}/{len(lines)} passed\n")

questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
expected_ids = []
for line in open("eval/expected.md", encoding="utf-8"):
    if re.match(r"^\d+\. ", line):
        found = re.search(r"\(([^()]*)\)\s*$", line).group(1)
        expected_ids.append(re.findall(r"kb-\d{3}", found))   # [] for "(no KB entry)"

def print_wrapped(text):
    """Print a long line wrapped at about 90 characters; continuation lines are indented."""
    print(textwrap.fill(text, width=90, initial_indent="     ", subsequent_indent="         ",
                        break_long_words=False, break_on_hyphens=False))

print("=== 2. Handover detector + retrieval on the 15 test questions ===")
for i, (q, exp) in enumerate(zip(questions, expected_ids), 1):
    print(f"Q{i}: {q}")
    print_wrapped(f"words used: {sorted(words(translate_hinglish(q)))}")
    if is_order_status(q):
        print("     HANDOVER (no retrieval, no LLM)")
    chosen, scores = retrieve(q)
    got = [e["id"] for e in chosen]
    shown = ", ".join(f"{i_d}({scores[i_d]})" for i_d in got)
    hits = [e for e in exp if e in got]
    result = f"{len(hits)}/{len(exp)} expected ids retrieved" if exp else "n/a (no KB entry expected)"
    print_wrapped(f"retrieved (score): {shown}")
    print(f"     expected: {exp or 'none'}  ->  {result}")
