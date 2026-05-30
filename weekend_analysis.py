import json
from pathlib import Path
import datetime
import statistics

DATA_DIR = Path("data/history")

daily_totals = []

for file in sorted(DATA_DIR.glob("*.json")):
    with open(file, "r") as f:
        data = json.load(f)

    date_str = data["date"]
    total = sum(data["services"].values())

    date_obj = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
    weekday = date_obj.strftime("%A")

    daily_totals.append({
        "date": date_str,
        "weekday": weekday,
        "total": total
    })

# Separate weekdays vs weekends
weekend_costs = [d["total"] for d in daily_totals if d["weekday"] in ["Saturday", "Sunday"]]
weekday_costs = [d["total"] for d in daily_totals if d["weekday"] not in ["Saturday", "Sunday"]]

print("=== Daily Totals ===")
for d in daily_totals:
    print(f"{d['date']} ({d['weekday']}): ${d['total']:.2f}")

print("\n=== Summary ===")

if weekend_costs:
    print(f"Average Weekend Cost: ${statistics.mean(weekend_costs):.2f}")

if weekday_costs:
    print(f"Average Weekday Cost: ${statistics.mean(weekday_costs):.2f}")

if weekend_costs and weekday_costs:
    diff = statistics.mean(weekday_costs) - statistics.mean(weekend_costs)
    print(f"Average Difference: ${diff:.2f}")
