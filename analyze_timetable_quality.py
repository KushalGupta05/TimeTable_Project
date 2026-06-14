import json
from collections import defaultdict

file_path = 'timetable_enhanced_nep.json'
try:
    with open(file_path, 'r') as f:
        data = json.load(f)
except Exception as e:
    print(f"Error loading {file_path}: {e}")
    exit(1)

# Group by group
groups = defaultdict(list)
for session in data:
    groups[session['group']].append(session)

# Pick a group to analyze
available_groups = sorted(list(groups.keys()))
target_group = "IT 4-A"
group_sessions = groups[target_group]

# Separate into batches
batches = defaultdict(list)
common_sessions = []
for s in group_sessions:
    if s.get('batch'):
        batches[s['batch']].append(s)
    else:
        common_sessions.append(s)

    # Pick a batch for deep dive
    target_batch = target_group
    full_batch_timetable = common_sessions

# Organize by day and time
days = {0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday", 5: "Saturday"}
timetable = defaultdict(list)
for s in full_batch_timetable:
    timetable[s['day']].append(s)

print(f"\nAnalysis for Student in Batch: {target_batch if target_batch else target_group}")
for d in range(6):
    if d not in timetable:
        continue
    print(f"\n--- {days[d]} ---")
    sorted_sessions = sorted(timetable[d], key=lambda x: x['start_slot'])
    
    last_end = None
    gaps = 0
    total_hours = 0
    rooms_visited = []
    
    for s in sorted_sessions:
        if last_end is not None and s['start_slot'] > last_end:
            gap_size = s['start_slot'] - last_end
            gaps += gap_size
            print(f"  [GAP: {gap_size} hour(s)]")
        elif last_end is not None and s['start_slot'] < last_end:
            print(f"  [OVERLAP DETECTED! {s['time']} conflicts with previous session]")
        
        print(f"  {s['time']} | {s['subject']} ({s['type']}) | {s['room']} | {s['faculty']}")
        last_end = s['end_slot']
        total_hours += (s['end_slot'] - s['start_slot'])
        rooms_visited.append(s['room'])
    
    print(f"  Stats: {total_hours}h work, {gaps}h gaps, Rooms: {', '.join(rooms_visited)}")

# General stats across all groups for context
all_gaps = []
all_day_lengths = []
for g, sess in groups.items():
    g_days = defaultdict(list)
    for s in sess:
        g_days[s['day']].append(s)
    for d, d_sess in g_days.items():
        sorted_d = sorted(d_sess, key=lambda x: x['start_slot'])
        if not sorted_d: continue
        day_gaps = 0
        last_e = sorted_d[0]['end_slot']
        for s in sorted_d[1:]:
            if s['start_slot'] > last_e:
                day_gaps += (s['start_slot'] - last_e)
            last_e = s['end_slot']
        all_gaps.append(day_gaps)
        all_day_lengths.append(sorted_d[-1]['end_slot'] - sorted_d[0]['start_slot'])

# Student Perspective Evaluation
print("\n--- Student Perspective Evaluation ---")
# 1. Day Start Consistency
starts = [min(s['start_slot'] for s in timetable[d]) for d in timetable if timetable[d]]
if starts:
    earliest = min(starts)
    latest = max(starts)
    print(f"Morning routine: Earliest start is {earliest}, Latest start is {latest}. (Range: {latest-earliest}h)")
    if latest - earliest > 2:
        print("  - Student Opinion: 'My sleep schedule is inconsistent.'")

# 2. Gaps
current_gaps = []
for d, d_sess in timetable.items():
    sorted_d = sorted(d_sess, key=lambda x: x['start_slot'])
    day_gaps = 0
    if not sorted_d: continue
    last_e = sorted_d[0]['end_slot']
    for s in sorted_d[1:]:
        if s['start_slot'] > last_e:
            day_gaps += (s['start_slot'] - last_e)
        last_e = s['end_slot']
    current_gaps.append(day_gaps)

max_gap = max(current_gaps) if current_gaps else 0
print(f"Max gap in a day for this student: {max_gap}h")
if max_gap >= 2:
    print(f"  - Student Opinion: 'The {max_gap}h gaps are annoying.'")
else:
    print("  - Student Opinion: 'Gaps are minimal or non-existent. Great!'")

# 3. Lunch break
lunch_slot = 3
has_lunch = []
for d in range(6):
    if d not in timetable: continue
    slots = set()
    for s in timetable[d]:
        for i in range(s['start_slot'], s['end_slot']):
            slots.add(i)
    if lunch_slot not in slots:
        has_lunch.append(days[d])

if len(has_lunch) < 5:
    missing_lunch = [d for d in [days[i] for i in range(5)] if d not in has_lunch]
    if missing_lunch:
        print(f"  - Student Opinion: 'I have no lunch break on {', '.join(missing_lunch)}! This is brutal.'")
    else:
        print("  - Student Opinion: 'Lunch breaks are well-timed.'")
else:
    print("  - Student Opinion: 'At least I get to eat lunch every day.'")

# 4. Day Length
avg_len = sum(all_day_lengths)/len(all_day_lengths) if all_day_lengths else 0
print(f"Average Day Length: {avg_len:.2f} hours.")
if avg_len < 4:
    print("  - Student Opinion: 'The days are quite short, which is nice, but maybe too many empty slots?'")
elif avg_len > 7:
    print("  - Student Opinion: 'The days are very long and exhausting.'")
