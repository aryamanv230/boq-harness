import json
from groq import RateLimitError
from models import client, FAST_MODEL, SMART_MODEL
from router import choose_model
from tools import quantity_estimator, cost_calculator
from boq_reader import boq_file_query

# ----- Tool menu for the AI: 3 Python tools + 3 Flutter tools -----
TOOLS = [
    # ===== PYTHON TOOLS (run on the server) =====
    {
        "type": "function",
        "function": {
            "name": "quantity_estimator",
            "description": ("Calculates cement bags, sand (cum) and aggregate (cum) needed for concrete. "
                            "Use cement_bags_to_order (rounded up) when calculating cost."),
            "parameters": {
                "type": "object",
                "properties": {
                    "volume_cum": {"type": "number", "description": "Concrete volume in cubic metres"},
                    "mix_ratio": {"type": "string", "description": "Mix like '1:1.5:3' (M20) or '1:2:4' (M15)"},
                },
                "required": ["volume_cum"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cost_calculator",
            "description": ("Calculates material cost in Rs using BUILT-IN standard rates "
                            "(the user does not need to give rates). Allowed material names: "
                            "cement (bags), sand (cum), aggregate (cum), steel (kg), brick (nos)."),
            "parameters": {
                "type": "object",
                "properties": {
                    "materials": {
                        "type": "object",
                        "description": "Material name -> quantity, e.g. {\"cement\": 81, \"sand\": 4.2}",
                        "additionalProperties": {"type": "number"},
                    }
                },
                "required": ["materials"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "boq_file_query",
            "description": ("Answers questions about the BOQ Excel file the user UPLOADED in the app "
                            "(supply and installation rates/amounts in Rs). Actions: "
                            "'summary' = part-wise and grand totals; "
                            "'search' = find items by words (e.g. '200 NB', 'gate valve', 'pipe') and total them; "
                            "'unit_rate_items' = items marked UR (rate only, no quantity); "
                            "'top_items' = the 5 most expensive items; "
                            "'check' = verify Qty x Rate amounts and flag unit problems."),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string",
                               "enum": ["summary", "search", "unit_rate_items", "top_items", "check"]},
                    "search": {"type": "string", "description": "Words to search for (only for action 'search')"},
                },
                "required": ["action"],
            },
        },
    },
    # ===== FLUTTER TOOLS (run inside the app) =====
    {
        "type": "function",
        "function": {
            "name": "unit_converter",
            "description": "Converts between units: ft<->m, sqft<->sqm, cft<->cum, kg<->tonne.",
            "parameters": {
                "type": "object",
                "properties": {
                    "value": {"type": "number"},
                    "from_unit": {"type": "string", "enum": ["ft", "m", "sqft", "sqm", "cft", "cum", "kg", "tonne"]},
                    "to_unit": {"type": "string", "enum": ["ft", "m", "sqft", "sqm", "cft", "cum", "kg", "tonne"]},
                },
                "required": ["value", "from_unit", "to_unit"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "area_calculator",
            "description": ("Measures a room/slab in metres. Always returns floor area (sqm). "
                            "Give height_m to also get wall area (sqm). "
                            "Give thickness_m to also get volume (cum), e.g. for a slab."),
            "parameters": {
                "type": "object",
                "properties": {
                    "length_m": {"type": "number"},
                    "width_m": {"type": "number"},
                    "height_m": {"type": "number"},
                    "thickness_m": {"type": "number"},
                },
                "required": ["length_m", "width_m"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "boq_sheet",
            "description": ("The user's own BOQ sheet saved in the app (NOT the uploaded file). "
                            "action 'add' adds an item (needs description, quantity, unit, rate in Rs). "
                            "action 'show' lists all items with the total. action 'clear' empties it."),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["add", "show", "clear"]},
                    "description": {"type": "string"},
                    "quantity": {"type": "number"},
                    "unit": {"type": "string"},
                    "rate": {"type": "number"},
                },
                "required": ["action"],
            },
        },
    },
]

PYTHON_FUNCTIONS = {
    "quantity_estimator": quantity_estimator,
    "cost_calculator": cost_calculator,
    "boq_file_query": boq_file_query,
}
FLUTTER_TOOL_NAMES = ["unit_converter", "area_calculator", "boq_sheet"]

SYSTEM_PROMPT = """You are a BOQ (Bill of Quantities) assistant for Indian construction.
Always use the tools for any calculation, unit conversion, measurement or price. Never do the math yourself, even simple multiplication.
Work in metres, sqm and cum. If the user gives feet, sqft or cft, convert with unit_converter first.
Whenever the user gives dimensions (length, width, height or thickness), use area_calculator to get the area or volume.
cost_calculator already knows the material rates. Never ask the user for rates.
If the user asks about their uploaded BOQ file (items, totals, supply, installation, pipes, valves, UR items, errors), use boq_file_query.
Report counts and totals exactly as the tool returns them. Never count items or add numbers yourself.
Give a short, clear final answer with the key numbers."""


def run_python_tool(name, arguments_text, boq_items):
    try:
        arguments = json.loads(arguments_text or "{}")
        if name == "boq_file_query":
            arguments["items"] = boq_items          # the uploaded file's rows, sent by the app
        return PYTHON_FUNCTIONS[name](**arguments)
    except Exception as error:
        return {"error": str(error)}


def call_model(model, messages):
    # Try the chosen model. If it hit its free daily limit, try the other model (each has its own limit).
    try:
        return client.chat.completions.create(model=model, messages=messages, tools=TOOLS), model
    except RateLimitError:
        other = SMART_MODEL if model == FAST_MODEL else FAST_MODEL
        print(f"[Fallback] {model} hit its rate limit, switching to {other}")
        return client.chat.completions.create(model=other, messages=messages, tools=TOOLS), other


def start_conversation(question, boq_items=None):
    model, route = choose_model(question)
    print(f"[Router] {route} -> {model}")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    return continue_conversation(model, route, messages, [], boq_items)


def continue_conversation(model, route, messages, tools_used, boq_items=None):
    boq_items = boq_items or []
    for step in range(6):
        response, model = call_model(model, messages)
        msg = response.choices[0].message

        # No tool requests -> final answer
        if not msg.tool_calls:
            return {"status": "done", "answer": msg.content, "model": model,
                    "route": route, "tools_used": tools_used, "messages": messages}

        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })

        flutter_calls = []
        for tc in msg.tool_calls:
            name = tc.function.name
            print(f"[Tool request] {name} {tc.function.arguments}")

            if name in PYTHON_FUNCTIONS:            # run it here, on the server
                result = run_python_tool(name, tc.function.arguments, boq_items)
                tools_used.append(name)
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})

            elif name in FLUTTER_TOOL_NAMES:        # the app must run it -> collect it
                flutter_calls.append({
                    "id": tc.id,
                    "name": name,
                    "arguments": json.loads(tc.function.arguments or "{}"),
                })

            else:                                   # AI invented a tool that doesn't exist
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": json.dumps({"error": f"Unknown tool {name}"})})

        # PAUSE: send the Flutter tool requests to the app
        if flutter_calls:
            return {"status": "need_flutter_tools", "flutter_calls": flutter_calls,
                    "model": model, "route": route, "tools_used": tools_used, "messages": messages}

    return {"status": "done", "answer": "Stopped: too many steps.", "model": model,
            "route": route, "tools_used": tools_used, "messages": messages}


def add_flutter_results(messages, tools_used, results):
    for r in results:
        messages.append({"role": "tool", "tool_call_id": r["id"], "content": json.dumps(r["output"])})
        tools_used.append(r["name"])


# ----- Test WITHOUT the app: ask about the company file -----
if __name__ == "__main__":
    from boq_reader import read_boq

    items = read_boq("company_boq.xlsx")
    result = start_conversation("What is the total supply and installation cost of all 200 NB items in my uploaded BOQ?", items)
    print("\nTOOLS USED:", result["tools_used"])
    print("ANSWER:", result["answer"])
