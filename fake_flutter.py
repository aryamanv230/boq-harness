# Fake versions of the 3 Flutter tools, ONLY for testing in Python.
# The real ones will be written in Dart inside the Flutter app.

CONVERSIONS = {
    ("ft", "m"): 0.3048,      ("m", "ft"): 3.28084,
    ("sqft", "sqm"): 0.092903, ("sqm", "sqft"): 10.7639,
    ("cft", "cum"): 0.0283168, ("cum", "cft"): 35.3147,
    ("tonne", "kg"): 1000,     ("kg", "tonne"): 0.001,
}

BOQ_ITEMS = []   # the "BOQ sheet" stored in the app


def unit_converter(value, from_unit, to_unit):
    factor = CONVERSIONS[(from_unit, to_unit)]
    return {"input": f"{value} {from_unit}", "result": round(value * factor, 3), "unit": to_unit}


def area_calculator(length_m, width_m, height_m=None, thickness_m=None):
    result = {"floor_area_sqm": round(length_m * width_m, 3)}
    if height_m:
        result["wall_area_sqm"] = round(2 * (length_m + width_m) * height_m, 3)
    if thickness_m:
        result["volume_cum"] = round(length_m * width_m * thickness_m, 3)
    return result


def boq_sheet(action, description=None, quantity=None, unit=None, rate=None):
    if action == "add":
        item = {"description": description, "quantity": quantity, "unit": unit,
                "rate": rate, "amount": round(quantity * rate, 2)}
        BOQ_ITEMS.append(item)
        return {"added": item, "item_count": len(BOQ_ITEMS)}
    if action == "clear":
        BOQ_ITEMS.clear()
        return {"cleared": True}
    total = sum(item["amount"] for item in BOQ_ITEMS)
    return {"items": BOQ_ITEMS, "total_inr": round(total, 2)}


def run_fake_flutter_tool(name, arguments):
    functions = {
        "unit_converter": unit_converter,
        "area_calculator": area_calculator,
        "boq_sheet": boq_sheet,
    }
    try:
        return functions[name](**arguments)
    except Exception as error:
        return {"error": str(error)}