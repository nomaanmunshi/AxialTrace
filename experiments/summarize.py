"""Summarize measured trials without assigning ground truth to delayed feedback."""
import csv
import statistics
import sys
from collections import defaultdict


def bounds(values):
    if not values:
        return "—"
    return f"{min(values)} / {statistics.median(values):g} / {max(values)}"


groups = defaultdict(list)
with open(sys.argv[1], newline="", encoding="utf-8") as source:
    for row in csv.DictReader(source):
        groups[row["mode"]].append(row)

print("| Mode | Alerts / runs | Alarm ticks | Alarm ms | Stationary ticks | Alarm + rest ticks | Travel subcounts |")
print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
for mode, rows in groups.items():
    alarms = sum(int(r["alert_tick"]) >= 0 for r in rows)
    stats = [bounds([int(r[key]) for r in rows if int(r[key]) >= 0])
             for key in ("latency_ticks", "latency_ms", "stationary_ticks", "alert_and_rest_ticks", "travel_subcounts")]
    print(f"| {mode} | {alarms}/{len(rows)} | " + " | ".join(stats) + " |")
