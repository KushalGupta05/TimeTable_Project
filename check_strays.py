import json
with open('timetable_active_session.json', 'r') as f:
    data = json.load(f)

group = "IT 2-A"
strays = [s for s in data if s['group'] == group and s['day_name'] in ['Monday', 'Wednesday', 'Thursday']]

for s in strays:
    print(f"{s['day_name']} | {s['subject']} | {s['faculty']} | {s['type']}")
