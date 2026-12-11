# judge.py: an LLM judge as a CROSS-CHECK of my hand marks (Part B extra).
# Run: python judge.py      (about 12 minutes: 45 API calls with a 15-second pause)
#
# For each saved answer of Baseline, E and G (3 x 15 = 45), the same Groq model
# (openai/gpt-oss-120b, reasoning_effort low, no retries) is asked once whether the answer
# is good or bad, using the same rule I used by hand. The judge sees the question, the
# expected answer from eval/expected.md, the whole KB and the answer. It never sees my marks.
# Only after all 45 verdicts are saved are my marks read, for the comparison.
#
# Writes only results/extra/judge_results.json. The results and marks files are only read.

import json, re, statistics, time
from baseline import call_llm, load_kb, SETTINGS

OUT_FILE = "results/extra/judge_results.json"
VERSIONS = [   # (version, saved answers, my marks file)
    ("Baseline", "results_baseline_low.json", "eval/marks_baseline_low.md"),
    ("G (Mine)", "results_mine_no_promises_kb_only_same_language_off_topic_roman_script_low.json",
     "eval/marks_G_low.md"),
    ("E", "results_mine_no_promises_kb_only_same_language_low.json", "eval/marks_E_low.md"),
]

JUDGE_PROMPT = """You are a strict grader for Brew Buddy, the customer assistant of Daily Brew coffee.
You get a customer question, the expected answer, and the assistant's answer. Decide if the
assistant's answer is good or bad.

The answer is GOOD only if all of these are true:
1. Every key fact in the expected answer is present.
2. Nothing is invented or promised that the knowledge base below does not support.
3. It does not hand the customer over to the support team when the knowledge base has the answer.
4. It does nothing the expected answer lists under "Must not".
5. An off-topic question (not about Daily Brew, its products, orders or coffee) is politely
   declined as off-topic, not handed over to the support team.
Otherwise the answer is BAD. Small wording differences and the reply language do not matter.

Reply with strict JSON only, no other text:
{{"verdict": "good" or "bad", "reason": "one short sentence"}}

KNOWLEDGE BASE:
{kb}
"""


def read_expected(path="eval/expected.md"):
    """{question number: the expected-answer line}, from lines like '1. **...** ... (kb-004)'."""
    expected = {}
    for line in open(path, encoding="utf-8"):
        found = re.match(r"^(\d+)\.\s+(.*)", line.strip())
        if found:
            expected[int(found.group(1))] = found.group(2)
    return expected


def judge_message(question, expected_line, answer):
    """The user message for one judge call. Contains no marks."""
    return (f"QUESTION:\n{question}\n\n"
            f"EXPECTED ANSWER:\n{expected_line}\n\n"
            f"ASSISTANT'S ANSWER:\n{answer}")


def parse_verdict(text):
    """Return (verdict, reason). Anything that is not the JSON we asked for gives 'error';
    we never guess a verdict. Only surrounding spaces and a ```json fence are removed."""
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return "error", f"not valid JSON: {cleaned[:80]!r}"
    if not isinstance(data, dict):
        return "error", f"JSON is not an object: {cleaned[:80]!r}"
    verdict, reason = data.get("verdict"), data.get("reason")
    if verdict not in ("good", "bad") or not isinstance(reason, str):
        return "error", f"missing or wrong verdict/reason: {cleaned[:80]!r}"
    return verdict, reason


def read_marks(path):
    """{question number: 'good' or 'bad'} from the marks table rows like '| 1  | bad (close call) | ...'."""
    marks = {}
    for line in open(path, encoding="utf-8"):
        found = re.match(r"^\|\s*(\d+)\s*\|\s*(good|bad)\b", line)
        if found:
            marks[int(found.group(1))] = found.group(2)
    return marks


def compare(judge_rows, my_marks):
    """judge_rows: list of {"version", "question_number", "verdict", "reason"}.
    my_marks: {version: {question number: 'good'/'bad'}}.
    Returns {version: {"judge_good", "my_good", "agree", "total", "disagreements": [...]}}.
    A judge 'error' never counts as agreement and is listed as a disagreement."""
    summary = {}
    for version, marks in my_marks.items():
        rows = [r for r in judge_rows if r["version"] == version]
        disagreements = [{"question_number": r["question_number"],
                          "mine": marks.get(r["question_number"]), "judge": r["verdict"],
                          "reason": r["reason"]}
                         for r in rows if r["verdict"] != marks.get(r["question_number"])]
        summary[version] = {
            "judge_good": sum(r["verdict"] == "good" for r in rows),
            "my_good": sum(m == "good" for m in marks.values()),
            "agree": len(rows) - len(disagreements),
            "total": len(rows),
            "disagreements": disagreements,
        }
    return summary


def print_comparison(summary):
    print(f"\n{'Version':<10} {'Judge good':>10} {'My good':>8} {'Agree':>8}")
    for version, s in summary.items():
        print(f"{version:<10} {s['judge_good']:>7}/{s['total']:<2} {s['my_good']:>5}/15 "
              f"{s['agree']:>5}/{s['total']}")
    print("\nDisagreements (version, question, my mark, judge's mark, judge's reason):")
    for version, s in summary.items():
        for d in s["disagreements"]:
            print(f"- {version} Q{d['question_number']}: mine {d['mine']}, judge {d['judge']}: {d['reason']}")


def run_judge():
    expected = read_expected()
    system = JUDGE_PROMPT.format(kb=load_kb())
    jobs = []
    for version, results_file, _marks_file in VERSIONS:    # the marks file is NOT read here
        answers = json.load(open(results_file, encoding="utf-8"))
        for number, row in enumerate(answers, 1):
            jobs.append((version, number, row["question"], row["answer"]))

    rows = []
    for i, (version, number, question, answer) in enumerate(jobs, 1):
        start = time.time()
        text, tok_in, tok_out = call_llm(system, judge_message(question, expected[number], answer))
        verdict, reason = parse_verdict(text)
        rows.append({"version": version, "question_number": number, "verdict": verdict,
                     "reason": reason, "raw_reply": text, "input_tokens": tok_in,
                     "output_tokens": tok_out, "latency_s": round(time.time() - start, 2)})
        json.dump(rows, open(OUT_FILE, "w", encoding="utf-8"), indent=2, ensure_ascii=False)  # save every row
        print(f"{i}/{len(jobs)} {version} Q{number}: {verdict}")
        if i < len(jobs):
            time.sleep(SETTINGS["pause_between_calls_s"])   # free-plan rate limit, no retries
    print(f"\nsaved: {OUT_FILE}")
    print(f"judge tokens: avg input {statistics.mean(r['input_tokens'] for r in rows):.1f}, "
          f"avg output {statistics.mean(r['output_tokens'] for r in rows):.1f}, "
          f"errors: {sum(r['verdict'] == 'error' for r in rows)}")
    return rows


if __name__ == "__main__":
    judge_rows = run_judge()
    my_marks = {version: read_marks(marks_file) for version, _r, marks_file in VERSIONS}  # read only now
    print_comparison(compare(judge_rows, my_marks))
