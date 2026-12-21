import io
import re
import openpyxl

FITTING_PATTERN = re.compile(r"\b(bend|bends|elbow|elbows|tee|tees|reducer|reducers|flange|flanges)\b")
LENGTH_UNITS = ("m", "mtr", "mtrs", "rmt", "meter", "meters", "metre", "metres")

# Words that identify each column in a BOQ header
SNO_WORDS = ("s.no", "s. no", "sno", "sr", "sl", "item no", "no.")
DESC_WORDS = ("description", "particular", "item of work")
UNIT_WORDS = ("unit", "uom")
QTY_WORDS = ("qty", "quantity", "quantities")
INSTALL_WORDS = ("install", "erection", "errection", "labour", "labor", "fixing", "i&c")
SKIP_WORDS = ("total", "sub total", "subtotal", "grand total", "carried", "brought forward")


def to_number(value):
    # Excel cells can contain numbers, "-" or "UR". Only real numbers count.
    if isinstance(value, (int, float)):
        return float(value)
    return 0.0


def cell_text(value):
    return str(value).strip().lower() if value is not None else ""


def fill_merged_cells(sheet):
    # A merged header like "Rate (INR)" over two columns is stored only in the first cell.
    # Copy it to every cell of the merge, so each column gets its full header text.
    values = {}
    for merged in sheet.merged_cells.ranges:
        top_left = sheet.cell(merged.min_row, merged.min_col).value
        for row in range(merged.min_row, merged.max_row + 1):
            for col in range(merged.min_col, merged.max_col + 1):
                values[(row, col)] = top_left
    return values


def find_columns(sheet):
    # Look in the first 40 rows for a header row with a description column and a qty column.
    merged = fill_merged_cells(sheet)
    rows = list(sheet.iter_rows(min_row=1, max_row=min(sheet.max_row, 40), max_col=30, values_only=True))

    def value(r, c):
        v = rows[r][c] if c < len(rows[r]) else None
        return v if v is not None else merged.get((r + 1, c + 1))

    for r in range(len(rows)):
        texts = [cell_text(value(r, c)) for c in range(len(rows[r]))]
        desc_cols = [c for c, t in enumerate(texts) if any(w in t for w in DESC_WORDS)]
        if not desc_cols:
            # a column called just "Item" (but not "Item No") can also be the description
            desc_cols = [c for c, t in enumerate(texts) if t.strip(" .:") == "item" or t.strip(" .:") == "items"]
        qty_cols = [c for c, t in enumerate(texts) if any(w == t.strip(" .()") or t.startswith(w) for w in QTY_WORDS)]
        if not desc_cols or not qty_cols:
            continue

        # Header text of each column = this row + up to 2 rows below (for "Rate" / "Supply" sub-headers)
        labels = []
        for c in range(len(texts)):
            parts = [cell_text(value(r + k, c)) for k in range(3) if r + k < len(rows)]
            labels.append(" ".join(p for p in parts if p))

        columns = {"desc": desc_cols[0], "qty": qty_cols[0]}
        for c, label in enumerate(labels):
            first = texts[c]
            if "sno" not in columns and any(first.startswith(w) for w in SNO_WORDS) and c != columns["desc"]:
                columns["sno"] = c
            elif "unit" not in columns and any(first.strip(" .()") == w for w in UNIT_WORDS):
                columns["unit"] = c
            elif "rate" in label or "amount" in label or "amt" in label:
                kind = "amount" if ("amount" in label or "amt" in label) else "rate"
                side = "install" if any(w in label for w in INSTALL_WORDS) else "supply"
                columns.setdefault(f"{side}_{kind}", c)

        # Data starts after the header row and any sub-header rows (rows with no numbers)
        start = r + 1
        while start < len(rows) and start <= r + 2 and not any(
                isinstance(v, (int, float)) for v in rows[start]):
            start += 1
        return columns, start + 1          # +1: Excel rows start at 1
    return None, None


def read_sheet(sheet, part_default):
    columns, first_row = find_columns(sheet)
    if not columns:
        return []

    def get(row, key):
        c = columns.get(key)
        return row[c] if c is not None and c < len(row) else None

    items = []
    part = part_default
    parent = ""
    for row in sheet.iter_rows(min_row=first_row, max_col=30, values_only=True):
        sno, desc, unit, qty = get(row, "sno"), get(row, "desc"), get(row, "unit"), get(row, "qty")
        if desc is None:
            continue
        desc_text = str(desc).strip()
        lower = desc_text.lower()

        if lower.startswith("summary"):
            break
        if isinstance(sno, str) and sno.strip().lower().startswith("part"):
            part = f"{sno.strip()}: {desc_text}"
            parent = ""
            continue
        if lower.rstrip(":") == "size" or lower.startswith(SKIP_WORDS):
            continue

        unit_rate_only = str(qty).strip().upper() == "UR"
        if unit is None or (not isinstance(qty, (int, float)) and not unit_rate_only):
            # A heading row (no unit or no quantity) -> parent of the size rows below
            parent = desc_text.split("\n")[0][:90]
            continue

        is_sub_item = isinstance(sno, float) and not sno.is_integer()
        if not is_sub_item:
            parent = ""
        if is_sub_item and parent:
            name = f"{parent} | Size {desc_text}"
        else:
            name = desc_text.split("\n")[0][:120]

        q = None if unit_rate_only else to_number(qty)
        s_rate, i_rate = to_number(get(row, "supply_rate")), to_number(get(row, "install_rate"))
        s_amt, i_amt = to_number(get(row, "supply_amount")), to_number(get(row, "install_amount"))
        # No amount column? Calculate it from Qty x Rate
        if "supply_amount" not in columns and q is not None:
            s_amt = q * s_rate
        if "install_amount" not in columns and q is not None:
            i_amt = q * i_rate

        items.append({
            "part": part,
            "sno": round(sno, 2) if isinstance(sno, (int, float)) else sno,
            "item": name,
            "unit": str(unit).strip().rstrip("."),
            "qty": q,
            "unit_rate_only": unit_rate_only,
            "supply_rate": s_rate,
            "install_rate": i_rate,
            "supply_amount": s_amt,
            "install_amount": i_amt,
        })
    return items


def read_boq(file_data):
    # file_data can be a file path (for testing) or the uploaded file's bytes (from the app)
    if isinstance(file_data, bytes):
        file_data = io.BytesIO(file_data)
    workbook = openpyxl.load_workbook(file_data, data_only=True)
    items = []
    for sheet in workbook.worksheets:          # read every sheet, not just the first
        items += read_sheet(sheet, part_default=sheet.title)
    return items


def short(item):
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
            compact = text.replace(" ", "")
            if all(w in text or w in compact for w in words):
                matches.append(i)
        return {"search": search,
                "matches_found": len(matches),
                "supply_total_of_matches": sum(i["supply_amount"] for i in matches),
                "installation_total_of_matches": sum(i["install_amount"] for i in matches),
                "combined_total_of_matches": sum(i["supply_amount"] + i["install_amount"] for i in matches),
                "items": [short(i) for i in matches[:25]]}

    if action == "unit_rate_items":
        ur = [i for i in items if i["unit_rate_only"]]
        count_by_part = {}
        for i in ur:
            name = i["part"] or "No part"
            count_by_part[name] = count_by_part.get(name, 0) + 1
        return {"total_count": len(ur),
                "count_by_part": count_by_part,
                "items": [short(i) for i in ur[:60]]}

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
