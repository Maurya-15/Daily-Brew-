# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
import glob, time, json
import os                                  # ADDED: to read the API key from the environment
from dotenv import load_dotenv             # ADDED: loads .env into the environment
from openai import OpenAI                  # ADDED: Groq speaks the same API format as OpenAI

load_dotenv()                                                            # ADDED
SETTINGS = json.load(open("config/settings.json", encoding="utf-8"))    # ADDED: model name and prices
API_KEY = os.getenv("GROQ_API_KEY")                                      # ADDED
if not API_KEY:                                                          # ADDED
    raise SystemExit("GROQ_API_KEY is missing. Copy .env.example to .env and add your key.")
client = OpenAI(                                                         # ADDED: one client, reused for every call
    api_key=API_KEY,
    base_url="https://api.groq.com/openai/v1",   # send requests to Groq instead of OpenAI
    max_retries=0,   # the library retries failed calls 2 times by default; we turn that off
)                    # so a hidden retry can never end up inside our latency numbers

def load_kb():
    text = ""
    for path in sorted(glob.glob("kb/*")):
        text += open(path, encoding="utf-8").read() + "\n"
    return text

SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}
"""

def call_llm(system, user):
    """Plug in your provider here (Claude, OpenAI, Gemini, Groq...).
    Must return: (answer_text, input_tokens, output_tokens).
    Most provider responses include token usage; use those numbers."""
    # ADDED: the Groq implementation.
    response = client.chat.completions.create(
        model=SETTINGS["model"],
        messages=[
            {"role": "system", "content": system},   # the system prompt with the KB
            {"role": "user", "content": user},       # the customer's question
        ],
        reasoning_effort=SETTINGS["reasoning_effort"],   # how much the model "thinks" first; same for both versions
    )
    answer_text = response.choices[0].message.content
    input_tokens = response.usage.prompt_tokens        # token counts reported by Groq
    output_tokens = response.usage.completion_tokens
    return answer_text, input_tokens, output_tokens

def answer(question):
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {"question": question, "answer": text,
            "input_tokens": tok_in, "output_tokens": tok_out,
            "latency_s": round(time.time() - start, 2)}

if __name__ == "__main__":
    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
    # CHANGED: was a one-line list comprehension. Now a loop that:
    # - saves the results file after EVERY question, so if a call fails (for example a
    #   rate-limit error) the answers already finished are not lost. There are no retries:
    #   the error stops the script.
    # - pauses between questions (outside the timer) to stay inside the free plan's limit.
    results = []
    for i, q in enumerate(questions, 1):
        results.append(answer(q))
        # CHANGED: added encoding="utf-8", and the file name now includes the reasoning
        # setting (e.g. results_baseline_low.json) so runs with other settings don't overwrite it.
        out_file = f"results_baseline_{SETTINGS['reasoning_effort']}.json"
        json.dump(results, open(out_file, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"{i}/{len(questions)} done")
        if i < len(questions):                        # no need to wait after the last question
            time.sleep(SETTINGS["pause_between_calls_s"])
    print("done:", len(results), "questions")
