import json
from collections import defaultdict

file_path = 'timetable_enhanced_nep.json'
with open(file_path, 'r') as f:
    data = json.load(f)

group = "IT 2-A"
sessions = [s for s in data if s['group'] == group and not s['batch']]

days = {0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday"}
for d_idx, d_name in days.items():
    print(f"\n--- {d_name} ---")
    day_sessions = sorted([s for s in sessions if s['day'] == d_idx], key=lambda x: x['start_slot'])
    last_end = None
    for s in day_sessions:
        if last_end and s['start_slot'] > last_end:
            print(f"  [GAP: {s['start_slot'] - last_end}h]")
        print(f"  {s['time']} | {s['subject']}")
        last_end = s['end_slot']
