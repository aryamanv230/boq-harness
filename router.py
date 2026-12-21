from models import client, FAST_MODEL, SMART_MODEL

ROUTER_PROMPT = """You are a router for a construction BOQ assistant.
Decide if the user's question is SIMPLE or COMPLEX.
SIMPLE: one calculation, one unit conversion, or one price lookup.
COMPLEX: several steps (e.g. measure + quantities + cost), comparisons, or a full BOQ.
Reply with exactly one word: SIMPLE or COMPLEX."""


def choose_model(question):
    response = client.chat.completions.create(
        model=FAST_MODEL,
        messages=[
            {"role": "system", "content": ROUTER_PROMPT},
            {"role": "user", "content": question},
        ],
    )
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
        print(f"{label:8} -> {model} | {q}")