import io
import re
import openpyxl

HEADER_WORDS = ("s.no", "s. no", "sr.no", "sr. no", "sl.no", "sl. no")
FITTING_PATTERN = re.compile(r"\b(bend|bends|elbow|elbows|tee|tees|reducer|reducers|flange|flanges)\b")
LENGTH_UNITS = ("m", "mtr", "mtrs", "rmt", "meter", "meters", "metre", "metres")


def to_number(value):
    # Excel cells can contain numbers, "-" or "UR". Only real numbers count.
    if isinstance(value, (int, float)):
        return float(value)
    return 0.0


def read_boq(file_data):
    # file_data can be a file path (for testing) or the uploaded file's bytes (from the app)
    if isinstance(file_data, bytes):
        file_data = io.BytesIO(file_data)
    sheet = openpyxl.load_workbook(file_data, data_only=True).active

    items = []
    part = ""        # e.g. "Part - A: Fire Pump Room"
    parent = ""      # the heading above size rows, e.g. "M.S. pipe Heavy Class C..."
    started = False

    for row in sheet.iter_rows(max_col=9, values_only=True):
        row = list(row) + [None] * (9 - len(row))
        sno, desc, unit, qty, s_rate, i_rate, s_amt, i_amt, make = row[:9]

        # Start reading after the header row ("S.No.", "Sr. No", ...)
        if str(sno).strip().lower().startswith(HEADER_WORDS):
            started = True
            continue
        if not started or desc is None:
            continue

        desc_text = str(desc).strip()

        # Stop at the summary section at the bottom
        if desc_text.lower().startswith("summary"):
            break

        # A new part, e.g. "Part - A"
        if isinstance(sno, str) and sno.strip().lower().startswith("part"):
            part = f"{sno.strip()}: {desc_text}"
            parent = ""
            continue

        # Rows that only say "Size" or "Size:"
        if desc_text.rstrip(":").lower() == "size":
            continue

        # A heading row (no unit) -> remember it as the parent of the size rows below
        if unit is None:
            parent = desc_text.split("\n")[0][:90]
            continue

        # Sub-items have numbers like 5.01; main items have whole numbers like 5
        is_sub_item = isinstance(sno, float) and not sno.is_integer()
        if not is_sub_item:
            parent = ""
        if is_sub_item and parent:
            name = f"{parent} | Size {desc_text}"
        else:
            name = desc_text.split("\n")[0][:120]

        unit_rate_only = str(qty).strip().upper() == "UR"
        items.append({
            "part": part,
            "sno": round(sno, 2) if isinstance(sno, (int, float)) else sno,
            "item": name,
            "unit": str(unit).strip().rstrip("."),
            "qty": None if unit_rate_only else to_number(qty),
            "unit_rate_only": unit_rate_only,
            "supply_rate": to_number(s_rate),
            "install_rate": to_number(i_rate),
            "supply_amount": to_number(s_amt),
            "install_amount": to_number(i_amt),
        })
    return items


def short(item):
    # A compact version of an item to send to the AI
    return {
        "sno": item["sno"],
        "part": item["part"].split(":")[0],
        "item": item["item"],
        "unit": item["unit"],
        "qty": "UR" if item["unit_rate_only"] else item["qty"],
        "supply_rate": item["supply_rate"],
        "install_rate": item["install_rate"],
        "supply_amount": item["supply_amount"],
        "install_amount": item["install_amount"],
    }


def boq_file_query(items, action, search=None):
    if not items:
        return {"error": "No BOQ file uploaded. Ask the user to click 'Upload BOQ' first."}

    if action == "summary":
        parts = {}
        for i in items:
            p = parts.setdefault(i["part"] or "No part",
                                 {"items": 0, "unit_rate_only": 0, "supply": 0.0, "installation": 0.0})
            p["items"] += 1
            if i["unit_rate_only"]:
                p["unit_rate_only"] += 1
            p["supply"] += i["supply_amount"]
            p["installation"] += i["install_amount"]
        supply = sum(i["supply_amount"] for i in items)
        install = sum(i["install_amount"] for i in items)
        return {"total_items": len(items),
                "unit_rate_only_items": sum(1 for i in items if i["unit_rate_only"]),
                "parts": parts,
                "supply_total": supply,
                "installation_total": install,
                "grand_total": supply + install}

    if action == "search":
        words = (search or "").lower().split()
        matches = []
        for i in items:
            text = (i["item"] + " " + i["part"]).lower()
            compact = text.replace(" ", "")      # so "200NB" also matches "200 NB"
            if all(w in text or w in compact for w in words):
                matches.append(i)
        return {"search": search,
                "matches_found": len(matches),
                "supply_total_of_matches": sum(i["supply_amount"] for i in matches),
                "installation_total_of_matches": sum(i["install_amount"] for i in matches),
                "items": [short(i) for i in matches[:25]]}

    if action == "unit_rate_items":
        ur = [i for i in items if i["unit_rate_only"]]
        return {"count": len(ur), "items": [short(i) for i in ur[:60]]}

    if action == "top_items":
        ranked = sorted(items, key=lambda i: i["supply_amount"] + i["install_amount"], reverse=True)
        return {"top_5": [short(i) for i in ranked[:5]]}

    if action == "check":
        mismatches = []
        unit_warnings = []
        for i in items:
            if not i["unit_rate_only"]:
                if (abs(i["qty"] * i["supply_rate"] - i["supply_amount"]) > 1
                        or abs(i["qty"] * i["install_rate"] - i["install_amount"]) > 1):
                    mismatches.append(short(i))
            if i["unit"].lower() in LENGTH_UNITS and FITTING_PATTERN.search(i["item"].lower()):
                unit_warnings.append(f"S.No {i['sno']}: fitting measured in '{i['unit']}' (usually Nos) - {i['item'][:70]}")
        return {"items_checked": len(items),
                "amount_mismatches": len(mismatches),
                "mismatch_items": mismatches[:10],
                "unit_warnings": len(unit_warnings),
                "unit_warning_list": unit_warnings[:15]}

    return {"error": f"Unknown action '{action}'. Use summary, search, unit_rate_items, top_items or check."}


if __name__ == "__main__":
    items = read_boq("company_boq.xlsx")
    print(len(items), "items read")
    print("SUMMARY:", boq_file_query(items, "summary"))
    check = boq_file_query(items, "check")
    print("Mismatches:", check["amount_mismatches"], "| Unit warnings:", check["unit_warnings"])
    found = boq_file_query(items, "search", "200 NB")
    print("200 NB items:", found["matches_found"],
          "| Supply:", found["supply_total_of_matches"],
          "| Installation:", found["installation_total_of_matches"])