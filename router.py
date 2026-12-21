import re
from models import client, FAST_MODEL, SMART_MODEL

ROUTER_PROMPT = """You are a router for a construction BOQ assistant.
Decide if the user's question is SIMPLE or COMPLEX.
SIMPLE: one calculation, one unit conversion, or one price lookup.
COMPLEX: several steps (e.g. measure + quantities + cost), comparisons, or a full BOQ.
Reply with exactly one word: SIMPLE or COMPLEX."""

# Words that usually mean a multi-step question (used only if the AI router fails)
COMPLEX_WORDS = {"cost", "costs", "total", "compare", "and", "check", "errors",
                 "expensive", "add", "boq", "volume", "materials"}


def rule_based_route(question):
    words = set(re.findall(r"[a-z]+", question.lower()))
    score = len(words & COMPLEX_WORDS)
    if score >= 2:
        return SMART_MODEL, "COMPLEX (rules)"
    return FAST_MODEL, "SIMPLE (rules)"


def choose_model(question):
    try:
        response = client.chat.completions.create(
            model=FAST_MODEL,
            messages=[
                {"role": "system", "content": ROUTER_PROMPT},
                {"role": "user", "content": question},
            ],
        )
    except Exception as error:
        # e.g. rate limit reached: don't block the question, use simple rules instead
        print(f"[Router] AI router failed ({type(error).__name__}), using keyword rules")
        return rule_based_route(question)

    decision = (response.choices[0].message.content or "").strip().upper()
    if "COMPLEX" in decision:
        return SMART_MODEL, "COMPLEX"
    return FAST_MODEL, "SIMPLE"


if __name__ == "__main__":
    tests = [
        "Convert 1200 sqft to sqm",
        "What is the price of one cement bag?",
        "Find the volume of a 6m x 5m x 0.15m slab, the cement bags for M20, and the total material cost",
        "Compare the cost of 1:2:4 and 1:1.5:3 concrete for 20 cum",
    ]
    for q in tests:
        model, label = choose_model(q)
        print(f"{label:16} -> {model} | {q}")
        print(f"{'rules would say':16} -> {rule_based_route(q)[1]}")
