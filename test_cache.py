# test_cache.py: offline tests for the answer cache in brewbuddy.py, using plain assert.
# Run: python test_cache.py
# Makes NO API calls: brewbuddy.call_llm is replaced by a fake function below.
# Uses its own cache file (cache/test_cache.json) and deletes it afterwards, so
# cache/answers.json is never touched.

import os, shutil, tempfile

os.environ.setdefault("GROQ_API_KEY", "not-used-by-these-tests")   # baseline.py stops if no key is set
import brewbuddy

HERE = os.path.dirname(os.path.abspath(__file__))
brewbuddy.CACHE_FILE = os.path.join(HERE, "cache", "test_cache.json")
G_LINES = ["no_promises", "kb_only", "same_language", "off_topic", "roman_script"]
CALLS = []                                   # every question the fake LLM was asked


def fake_llm(system, user):
    """Stands in for the real API: returns a fixed answer and token counts."""
    CALLS.append(user)
    return f"fake answer to: {user}", 400, 60


def failing_llm(system, user):
    CALLS.append(user)
    raise RuntimeError("fake API error")


def empty_llm(system, user):
    CALLS.append(user)
    return "   ", 400, 0


def fresh_cache(lines=G_LINES):
    """An empty cache with the real fingerprint, and the call log cleared."""
    if os.path.exists(brewbuddy.CACHE_FILE):
        os.remove(brewbuddy.CACHE_FILE)
    CALLS.clear()
    brewbuddy.call_llm = fake_llm
    return brewbuddy.load_cache(brewbuddy.setup_fingerprint(lines))


# ---------- tests ----------
def test_normalisation():
    key = brewbuddy.cache_key
    assert key("How long does cold brew last?") == key("how long does cold brew last")
    assert key("  HOW long   does cold brew LAST??! ") == "how long does cold brew last"
    assert key("Is delivery free?") == key("is delivery free")
    assert key("How long does cold brew last?") != key("Cold brew lasts how long?")   # word order kept
    assert key("Is delivery free?") != key("Do you charge for delivery?")            # paraphrase: no match


def test_hit_and_miss():
    cache = fresh_cache()
    first = brewbuddy.answer("How long does cold brew last?", G_LINES, cache=cache)
    assert first["cache"] == "miss" and first["input_tokens"] == 400 and len(CALLS) == 1
    second = brewbuddy.answer("how long does cold brew last", G_LINES, cache=cache)
    assert second["cache"] == "hit", second
    assert len(CALLS) == 1                                   # no second API call
    assert second["input_tokens"] == 0 and second["output_tokens"] == 0
    assert second["answer"] == first["answer"]
    other = brewbuddy.answer("Is delivery free?", G_LINES, cache=cache)
    assert other["cache"] == "miss" and len(CALLS) == 2


def test_cache_is_saved_and_reloaded():
    cache = fresh_cache()
    brewbuddy.answer("Is delivery free?", G_LINES, cache=cache)
    reloaded = brewbuddy.load_cache(brewbuddy.setup_fingerprint(G_LINES))
    assert brewbuddy.cache_key("Is delivery free?") in reloaded["answers"]


def test_fingerprint_change_clears_cache():
    cache = fresh_cache()
    brewbuddy.answer("Is delivery free?", G_LINES, cache=cache)
    # different prompt lines -> different fingerprint -> the saved answers are ignored
    other = brewbuddy.setup_fingerprint(["no_promises"])
    assert other != brewbuddy.setup_fingerprint(G_LINES)
    assert brewbuddy.load_cache(other)["answers"] == {}
    # a different model or KB hash also gives an empty cache
    changed = dict(brewbuddy.setup_fingerprint(G_LINES), kb_sha256="something else")
    assert brewbuddy.load_cache(changed)["answers"] == {}
    changed = dict(brewbuddy.setup_fingerprint(G_LINES), model="another-model")
    assert brewbuddy.load_cache(changed)["answers"] == {}


def test_kb_hash_changes_when_a_kb_file_changes():
    folder = tempfile.mkdtemp()
    try:
        path = os.path.join(folder, "kb-001.yaml")
        open(path, "w", encoding="utf-8").write("text: old")
        before = brewbuddy.files_hash(os.path.join(folder, "*"))
        open(path, "w", encoding="utf-8").write("text: new")
        assert brewbuddy.files_hash(os.path.join(folder, "*")) != before
        open(os.path.join(folder, "kb-002.yaml"), "w", encoding="utf-8").write("text: added")
        assert brewbuddy.files_hash(os.path.join(folder, "*")) != before
    finally:
        shutil.rmtree(folder)


def test_errors_are_not_cached():
    cache = fresh_cache()
    brewbuddy.call_llm = failing_llm
    try:
        brewbuddy.answer("Is delivery free?", G_LINES, cache=cache)
        assert False, "the error should reach the caller"
    except RuntimeError:
        pass
    assert cache["answers"] == {}
    brewbuddy.call_llm = fake_llm                            # next time it is a miss and calls again
    assert brewbuddy.answer("Is delivery free?", G_LINES, cache=cache)["cache"] == "miss"
    assert len(CALLS) == 2


def test_empty_answers_are_not_cached():
    cache = fresh_cache()
    brewbuddy.call_llm = empty_llm
    row = brewbuddy.answer("Is delivery free?", G_LINES, cache=cache)
    assert row["cache"] == "miss" and cache["answers"] == {}


def test_handover_is_not_cached():
    cache = fresh_cache()
    row = brewbuddy.answer("My order hasn't arrived.", G_LINES, cache=cache)
    assert row["handover"] is True and row["cache"] == "skip"
    assert CALLS == [] and cache["answers"] == {}


def test_without_cache_nothing_changes():
    fresh_cache()
    row = brewbuddy.answer("Is delivery free?", G_LINES)          # no cache argument
    assert "cache" not in row and row["input_tokens"] == 400
    assert not os.path.exists(brewbuddy.CACHE_FILE)               # nothing was written


def check_personal_question_is_not_cached(question):
    """Asked twice: both times the model is called, and nothing is saved."""
    cache = fresh_cache()
    first = brewbuddy.answer(question, G_LINES, cache=cache)
    second = brewbuddy.answer(question, G_LINES, cache=cache)
    assert first["cache"] == "personal" and second["cache"] == "personal", (first, second)
    assert len(CALLS) == 2                                   # both went to the model
    assert cache["answers"] == {}
    assert not os.path.exists(brewbuddy.CACHE_FILE)          # nothing written to disk


def test_order_id_is_not_cached():
    check_personal_question_is_not_cached("Can I cancel DB10231?")
    check_personal_question_is_not_cached("can i cancel db10231")   # lowercase too


def test_phone_number_is_not_cached():
    check_personal_question_is_not_cached("Can I cancel the order on 9876500011?")


def test_email_is_not_cached():
    check_personal_question_is_not_cached("Can I cancel the order for asha@example.com?")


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
    if os.path.exists(brewbuddy.CACHE_FILE):
        os.remove(brewbuddy.CACHE_FILE)
    print(f"\n{len(tests) - failed}/{len(tests)} tests passed")
    raise SystemExit(1 if failed else 0)
