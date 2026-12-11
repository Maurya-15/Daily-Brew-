# brewbuddy.py: my cheaper version of Brew Buddy, built on top of baseline.py.
#
# How a question is handled:
#   1. If it is an order-status question ("where is my order?"), reply with a fixed
#      handover message. No LLM call, 0 tokens.
#   2. Otherwise pick the top 3 KB entries by keyword overlap (retrieval), plus kb-003
#      if it is a health question, and send only those to the LLM.
#
# It reuses call_llm(), SYSTEM_PROMPT, load_kb() and SETTINGS from baseline.py, so both
# versions use the same model, reasoning setting, token counting and timing.
#
# Run:  python brewbuddy.py [full_kb] [no_promises] [kb_only] [same_language] [off_topic] [roman_script]
#   (no words)                           -> run A: retrieval + handover, baseline prompt
#   no_promises kb_only same_language    -> run E: A + all three extra prompt lines
#   full_kb no_promises kb_only same_language -> run F: whole KB + the three lines,
#                                           no retrieval, no handover
#   no_promises kb_only same_language off_topic roman_script -> run G: E + two more lines
#   add the word cache to any of these   -> same run with the answer cache switched on
#                                           (G + cache: ... off_topic roman_script cache)

import glob, hashlib, json, os, re, sys, time, statistics
import yaml
from baseline import call_llm, SYSTEM_PROMPT, load_kb, SETTINGS

# ---------- Extra system prompt lines (each can be switched on separately) ----------
EXTRA_LINES = {
    "no_promises": "Never promise actions you cannot do yourself, such as giving a refund, "
                   "sending a replacement or checking an order. Say that the support team can help instead.",
    "kb_only": "Use only facts from the knowledge base. Do not invent numbers, dates, prices "
               "or advice that are not in it.",
    "same_language": "Reply in the same language and script as the customer. For example, reply "
                     "to Hinglish written in English letters in Hinglish written in English letters.",
    "off_topic": "If the question is not about Daily Brew, its products, orders or coffee, politely say "
                 "you can only help with Daily Brew questions. Do not offer to connect the customer "
                 "to the support team.",
    "roman_script": "If the customer writes in English letters, including Hinglish, reply only in English "
                    "letters. Never use Devanagari or any other script unless the customer wrote in it. "
                    "Write Hindi words in English letters, for example 'kitne din'.",
}

# ---------- Order-status handover (no LLM) ----------
# Only whole "where is my order" phrases trigger it. The words "order" or "delivery" on
# their own do not, and neither does an order ID on its own.
STATUS_PHRASES = [
    "where is my order", "where's my order", "wheres my order",
    "hasn't arrived", "hasnt arrived", "has not arrived", "not arrived",
    "haven't received", "havent received", "have not received", "not received",
    "didn't receive", "didnt receive", "did not receive", "not delivered",
    "track my order", "tracking", "order status", "status of my order",
    "kab aayega", "kab ayega", "kab milega", "kahan hai", "kaha hai",
    "nahi aaya", "nahi mila",
]
HANDOVER_REPLY = ("Orders ship in 1–2 business days and delivery takes 3–7 business days "
                  "depending on your pin code. Please share your order number and I'll connect "
                  "you with our support team, who can check its status.")   # facts from kb-004

def is_order_status(question):
    text = question.lower().replace("’", "'")   # treat curly and straight apostrophes the same
    return any(phrase in text for phrase in STATUS_PHRASES)

# ---------- Retrieval (keyword overlap) ----------
STOPWORDS = {
    # English filler words
    "a", "an", "the", "is", "are", "am", "was", "be", "i", "me", "my", "you", "your", "we",
    "our", "it", "its", "to", "of", "in", "on", "for", "and", "or", "do", "does", "did",
    "can", "could", "will", "would", "should", "what", "how", "when", "why", "which", "who",
    "there", "this", "that", "have", "has", "any", "with", "at", "from", "by", "about",
    "after", "if", "so", "not", "no",
    # Hinglish filler words
    "hai", "hain", "hu", "hoon", "ho", "mein", "ke", "ka", "ki", "ko", "se", "kya", "toh",
    "bhi", "sakta", "sakti", "sakte", "hota", "hoti", "mera", "meri", "aur",
}
HEALTH_WORDS = {"pregnant", "pregnancy", "heart", "doctor", "medicine", "medication",
                "medical", "health", "blood", "pressure", "diabetes", "diabetic", "bp"}

SYNONYMS = json.load(open("config/synonyms.json", encoding="utf-8"))
SYNONYMS.pop("_note", None)

def words(text):
    """Lowercase, split into words, drop filler words, strip one trailing 's'."""
    result = set()
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOPWORDS:
            continue
        if w.endswith("s"):
            w = w[:-1]
        if w:
            result.add(w)
    return result

def translate_hinglish(question):
    """Replace Hinglish words with English ones. Longer phrases first, whole words only."""
    text = question.lower()
    for hinglish in sorted(SYNONYMS, key=len, reverse=True):
        text = re.sub(r"\b" + re.escape(hinglish) + r"\b", SYNONYMS[hinglish], text)
    return text

def load_kb_entries():
    """Each KB file as a dict: id, topic, text, and raw (the file exactly as on disk)."""
    entries = []
    for path in sorted(glob.glob("kb/*")):
        raw = open(path, encoding="utf-8").read()
        data = yaml.safe_load(raw)
        data["raw"] = raw
        entries.append(data)
    return entries

KB_ENTRIES = load_kb_entries()

def retrieve(question):
    """Return (chosen entries, scores). Top k by keyword overlap, plus kb-003 for health."""
    q_words = words(translate_hinglish(question))
    scored = []
    for entry in KB_ENTRIES:
        entry_words = words(entry["topic"] + " " + entry["text"])
        score = len(q_words & entry_words)          # how many question words the entry contains
        scored.append((score, entry["id"], entry))
    scored.sort(key=lambda s: (-s[0], s[1]))       # highest score first; ties -> lower id
    chosen = [s[2] for s in scored[:SETTINGS["top_k"]]]
    if q_words & HEALTH_WORDS and all(e["id"] != "kb-003" for e in chosen):
        chosen.append(next(e for e in KB_ENTRIES if e["id"] == "kb-003"))   # extra 4th entry
    scores = {s[1]: s[0] for s in scored}
    return chosen, scores

# ---------- Answer cache (optional, switched on with the word "cache") ----------
# If a question was answered before with exactly the same setup, reuse that answer:
# no API call, 0 tokens. Only near-identical text matches (see cache_key); a question
# asked in other words is a miss and goes to the model as usual.
CACHE_FILE = "cache/answers.json"

def cache_key(question):
    """Lowercase, remove punctuation, collapse spaces. Word order is kept.
    'How long does cold brew last?' and 'how long  does cold brew last' give the same key."""
    text = re.sub(r"[^\w\s]", "", question.lower())   # \w = letters, digits, _ ; \s = spaces
    return " ".join(text.split())

# Questions with personal details are never looked up in or saved to the cache,
# so order IDs, phone numbers and emails are never stored in cache/answers.json.
PERSONAL_PATTERNS = [
    r"\bdb\d+",          # an order ID: DB followed by digits (the question is lowercased first)
    r"\d{6,}",            # 6 or more digits in a row, e.g. a phone number
    r"\S+@\S+",          # an email address: an @ with text on both sides
]

def has_personal_details(question):
    text = question.lower()
    return any(re.search(pattern, text) for pattern in PERSONAL_PATTERNS)

def files_hash(pattern):
    """One SHA-256 hash over the names and bytes of every file matching pattern.
    If any file changes, is added or is removed, the hash changes."""
    h = hashlib.sha256()
    for path in sorted(glob.glob(pattern)):
        h.update(os.path.basename(path).encode("utf-8"))
        h.update(open(path, "rb").read())
    return h.hexdigest()

def setup_fingerprint(line_names, full_kb=False):
    """Everything that can change an answer. A cache saved with a different fingerprint is ignored."""
    prompt_text = SYSTEM_PROMPT + "".join(EXTRA_LINES[n] for n in line_names)
    return {
        "model": SETTINGS["model"],
        "reasoning_effort": SETTINGS["reasoning_effort"],
        "prompt_lines": list(line_names),
        "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),  # catches edited wording
        "kb_sha256": files_hash("kb/*"),
        "synonyms_sha256": files_hash("config/synonyms.json"),   # changes which entries retrieval picks
        "top_k": SETTINGS["top_k"],
        "full_kb": full_kb,
    }

def load_cache(fingerprint):
    """Return {"fingerprint": ..., "answers": {key: {...}}}. Starts empty if there is no
    cache file or if it was saved with a different setup."""
    if os.path.exists(CACHE_FILE):
        saved = json.load(open(CACHE_FILE, encoding="utf-8"))
        if saved.get("fingerprint") == fingerprint:
            return saved
        print("cache: setup changed (model, prompt, KB or settings), starting with an empty cache")
    return {"fingerprint": fingerprint, "answers": {}}

def save_cache(cache):
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    json.dump(cache, open(CACHE_FILE, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# ---------- Answering ----------
def build_prompt(kb_text, line_names):
    # The baseline prompt word for word, with any extra lines placed just before the KB.
    prompt = SYSTEM_PROMPT
    if line_names:
        extra = "".join(EXTRA_LINES[name] + "\n" for name in line_names)
        prompt = prompt.replace("KNOWLEDGE BASE:", extra + "\nKNOWLEDGE BASE:")
    return prompt.format(kb=kb_text)

def answer(question, line_names, full_kb=False, cache=None):
    """cache=None: no caching, exactly as before. Otherwise a dict from load_cache()."""
    start = time.time()   # timer covers handover check + cache lookup + retrieval + LLM call
    if not full_kb and is_order_status(question):
        row = {"question": question, "answer": HANDOVER_REPLY,
               "input_tokens": 0, "output_tokens": 0,
               "latency_s": round(time.time() - start, 2),
               "handover": True, "retrieved_ids": []}
        if cache is not None:
            row["cache"] = "skip"        # handover is already free, so it is never cached
        return row
    use_cache = cache is not None and not has_personal_details(question)
    if use_cache:
        hit = cache["answers"].get(cache_key(question))
        if hit:
            return {"question": question, "answer": hit["answer"],
                    "input_tokens": 0, "output_tokens": 0,      # no API call
                    "latency_s": round(time.time() - start, 2),
                    "handover": False, "retrieved_ids": hit["retrieved_ids"],
                    "cache": "hit", "cached_from": hit["question"]}
    if full_kb:
        kb_text, ids = load_kb(), [e["id"] for e in KB_ENTRIES]
    else:
        chosen, _ = retrieve(question)
        # Same raw file format as the baseline, so savings come only from sending fewer entries.
        kb_text = "".join(e["raw"] + "\n" for e in chosen)
        ids = [e["id"] for e in chosen]
    # If the call fails, the error stops here, before anything is saved to the cache.
    text, tok_in, tok_out = call_llm(build_prompt(kb_text, line_names), question)
    row = {"question": question, "answer": text,
           "input_tokens": tok_in, "output_tokens": tok_out,
           "latency_s": round(time.time() - start, 2),
           "handover": False, "retrieved_ids": ids}
    if cache is not None and not use_cache:
        row["cache"] = "personal"        # personal details: model called as normal, nothing saved
    elif use_cache:
        row["cache"] = "miss"
        if text and text.strip():        # never cache an empty answer
            cache["answers"][cache_key(question)] = {
                "question": question, "answer": text, "retrieved_ids": ids,
                "input_tokens": tok_in, "output_tokens": tok_out}   # what the first call cost
            save_cache(cache)
    return row

if __name__ == "__main__":
    args = sys.argv[1:]
    full_kb = "full_kb" in args
    use_cache = "cache" in args
    line_names = [a for a in args if a not in ("full_kb", "cache")]
    unknown = [n for n in line_names if n not in EXTRA_LINES]
    if unknown:
        raise SystemExit(f"Unknown option(s): {unknown}. Use: full_kb cache {list(EXTRA_LINES)}")
    cache = load_cache(setup_fingerprint(line_names, full_kb)) if use_cache else None

    label = "_".join(args) if args else "none"
    out_file = f"results_mine_{label}_{SETTINGS['reasoning_effort']}.json"
    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]

    results = []
    for i, q in enumerate(questions, 1):
        r = answer(q, line_names, full_kb, cache)
        results.append(r)
        json.dump(results, open(out_file, "w", encoding="utf-8"), indent=2, ensure_ascii=False)  # save after every question
        print(f"{i}/{len(questions)} done" + (" (handover, no LLM)" if r["handover"] else "")
              + (" (cache hit, no LLM)" if r.get("cache") == "hit" else ""))
        called_llm = not r["handover"] and r.get("cache") != "hit"
        if called_llm and i < len(questions):
            time.sleep(SETTINGS["pause_between_calls_s"])   # pause only after real LLM calls, outside the timer

    lat = [r["latency_s"] for r in results]
    print("saved:", out_file)
    print("questions:", len(results), "| skipped the LLM (handover):", sum(r["handover"] for r in results))
    if cache is not None:
        print("cache hits:", sum(r.get("cache") == "hit" for r in results))
    print("averages include handover rows (0 tokens):")
    print("  avg input tokens :", round(statistics.mean(r["input_tokens"] for r in results), 1))
    print("  avg output tokens:", round(statistics.mean(r["output_tokens"] for r in results), 1))
    print("  avg latency (s)  :", round(statistics.mean(lat), 2), "| median:", round(statistics.median(lat), 2))
