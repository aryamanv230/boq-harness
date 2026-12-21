import math   # NEW: gives us math.ceil (round up)

# ---------- TOOL 1: Quantity Estimator ----------
def quantity_estimator(volume_cum, mix_ratio="1:1.5:3"):
    parts = mix_ratio.split(":")
    cement_part = float(parts[0])
    sand_part = float(parts[1])
    aggregate_part = float(parts[2])
    total_parts = cement_part + sand_part + aggregate_part

    dry_volume = volume_cum * 1.54

    cement_volume = dry_volume * cement_part / total_parts
    sand_volume = dry_volume * sand_part / total_parts
    aggregate_volume = dry_volume * aggregate_part / total_parts

    cement_bags = cement_volume * 1440 / 50

    return {
        "cement_bags": round(cement_bags, 2),
        "cement_bags_to_order": math.ceil(cement_bags),   # NEW: 80.64 -> 81
        "sand_cum": round(sand_volume, 2),
        "aggregate_cum": round(aggregate_volume, 2),
    }


# ---------- TOOL 2: Cost Calculator ----------
RATES = {
    "cement": 400,
    "sand": 1800,
    "aggregate": 1600,
    "steel": 68,
    "brick": 9,
}

def cost_calculator(materials):
    total = 0
    lines = []
    for name, quantity in materials.items():
        rate = RATES[name]
        amount = quantity * rate
        total = total + amount
        lines.append(f"{name}: {quantity} x Rs {rate} = Rs {round(amount, 2)}")
    return {"lines": lines, "total_inr": round(total, 2)}


# ---------- TESTING ----------
if __name__ == "__main__":
    qty = quantity_estimator(10, "1:1.5:3")
    print(qty)

    cost = cost_calculator({
        "cement": qty["cement_bags_to_order"],
        "sand": qty["sand_cum"],
        "aggregate": qty["aggregate_cum"],
    })
    print(cost)