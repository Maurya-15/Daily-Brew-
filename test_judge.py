# test_judge.py: offline tests for judge.py, using plain assert. Makes NO API calls.
# Run: python test_judge.py

import os

os.environ.setdefault("GROQ_API_KEY", "not-used-by-these-tests")   # baseline.py stops if no key is set
import judge

PROMPTS = []                                 # every (system, user) pair the fake judge was sent


def fake_llm(system, user):
    PROMPTS.append((system, user))
    return '{"verdict": "good", "reason": "All key facts are present."}', 1500, 80


# ---------- tests ----------
def test_parse_good_and_bad():
    assert judge.parse_verdict('{"verdict": "good", "reason": "ok"}') == ("good", "ok")
    assert judge.parse_verdict('  {"verdict": "bad", "reason": "missing 1-2 days"}\n') == ("bad", "missing 1-2 days")
    assert judge.parse_verdict('```json\n{"verdict": "bad", "reason": "x"}\n```') == ("bad", "x")


def test_bad_json_becomes_error():
    for reply in ["good", "", None, "The answer is good.", '{"verdict": "good"', "[1, 2]",
                  '{"verdict": "great", "reason": "x"}', '{"verdict": "good"}',
                  '{"verdict": "Good", "reason": "x"}']:
        verdict, reason = judge.parse_verdict(reply)
        assert verdict == "error", (reply, verdict)


def test_expected_answers_are_read_by_number():
    expected = judge.read_expected()
    assert sorted(expected) == list(range(1, 16))
    assert "1–2 business days" in expected[1] and "₹399" in expected[15]


def test_marks_are_read():
    for _version, _results, marks_file in judge.VERSIONS:
        marks = judge.read_marks(marks_file)
        assert sorted(marks) == list(range(1, 16)), marks_file
    assert judge.read_marks("eval/marks_G_low.md")[1] == "bad"        # "bad (close call)"
    assert sum(m == "good" for m in judge.read_marks("eval/marks_baseline_low.md").values()) == 10
    assert sum(m == "good" for m in judge.read_marks("eval/marks_E_low.md").values()) == 9
    assert sum(m == "good" for m in judge.read_marks("eval/marks_G_low.md").values()) == 11


def test_judge_prompt_does_not_contain_my_marks():
    PROMPTS.clear()
    judge.call_llm = fake_llm
    judge.OUT_FILE = os.path.join("results", "extra", "test_judge_results.json")
    judge.SETTINGS["pause_between_calls_s"] = 0                       # no waiting in a test
    try:
        judge.run_judge()
    finally:
        if os.path.exists(judge.OUT_FILE):
            os.remove(judge.OUT_FILE)
    assert len(PROMPTS) == 45
    sent = "\n".join(system + user for system, user in PROMPTS)
    for _version, _results, marks_file in judge.VERSIONS:
        for line in open(marks_file, encoding="utf-8"):
            if line.startswith("|") and "|" in line[1:]:
                reason = line.split("|")[-2].strip()                    # my reason column
                if len(reason) > 25:
                    assert reason not in sent, reason
    for word in ["close call", "Total good", "marks_", "Retrieval hit"]:
        assert word not in sent, word


def test_comparison_counts():
    rows = [
        {"version": "V", "question_number": 1, "verdict": "good", "reason": "a"},
        {"version": "V", "question_number": 2, "verdict": "bad", "reason": "b"},
        {"version": "V", "question_number": 3, "verdict": "good", "reason": "c"},
        {"version": "V", "question_number": 4, "verdict": "error", "reason": "d"},
        {"version": "W", "question_number": 1, "verdict": "bad", "reason": "e"},
    ]
    marks = {"V": {1: "good", 2: "good", 3: "good", 4: "bad"}, "W": {1: "bad"}}
    s = judge.compare(rows, marks)
    assert s["V"]["judge_good"] == 2 and s["V"]["my_good"] == 3
    assert s["V"]["agree"] == 2 and s["V"]["total"] == 4
    assert [(d["question_number"], d["mine"], d["judge"]) for d in s["V"]["disagreements"]] == \
        [(2, "good", "bad"), (4, "bad", "error")]
    assert s["W"]["agree"] == 1 and s["W"]["disagreements"] == []


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in list(globals().items()) if name.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}: {str(e)[:300]}")
    print(f"\n{len(tests) - failed}/{len(tests)} tests passed")
    raise SystemExit(1 if failed else 0)
