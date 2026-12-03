import json
import sys
from collections import defaultdict

def analyze_timetable(json_path, faculty_capacities=None, lunch_slot=3):
    with open(json_path, 'r') as f:
        data = json.load(f)

    if faculty_capacities is None:
        faculty_capacities = {}

    # Group entries by Group and Day
    group_day_entries = defaultdict(lambda: defaultdict(list))
    # Group entries by Batch (Cohort) and Day
    batch_day_entries = defaultdict(lambda: defaultdict(list))

    for entry in data:
        day = entry['day']
        # Handle shared groups
        groups = entry.get('groups', [entry['group']])
        for group in groups:
            group_day_entries[group][day].append(entry)
            
            if entry.get('batch'):
                batch_day_entries[entry['batch']][day].append(entry)
            else:
                # Theory class applies to all batches of the group
                # We need to find what batches exist for this group
                pass # We will handle theory separately in cohort view

    # Map groups to their batches
    group_to_batches = defaultdict(set)
    for entry in data:
        if entry.get('batch'):
            group_to_batches[entry['group']].add(entry['batch'])

    # Final issues list
    issues = []

    # Detectors
    
    # 1. & 2. CRITICAL_GAP and LATE_DAY (Cohort View)
    for group_name, batches in group_to_batches.items():
        for batch_name in batches:
            for day in group_day_entries[group_name]:
                # Theory for group + Labs for batch
                theory_entries = [e for e in group_day_entries[group_name][day] if e['type'] == 'Theory']
                lab_entries = [e for e in batch_day_entries[batch_name][day]]
                cohort_entries = theory_entries + lab_entries
                
                if not cohort_entries:
                    continue

                # Get occupied slots
                occupied_slots = set()
                for e in cohort_entries:
                    start = e['start_slot']
                    duration = e['duration']
                    for s in range(start, start + duration):
                        occupied_slots.add(s)
                
                sorted_slots = sorted(list(occupied_slots))
                
                # Check LATE_DAY (no class by 10:30 -> index 2+)
                if sorted_slots and sorted_slots[0] >= 2:
                    issues.append({
                        "type": "LATE_DAY",
                        "group": batch_name,
                        "day": day,
                        "slots": [sorted_slots[0]],
                        "priority": 50 + sorted_slots[0] # Priority based on lateness
                    })

                # Check CRITICAL_GAP (> 2h academic)
                if len(sorted_slots) > 1:
                    first = sorted_slots[0]
                    last = sorted_slots[-1]
                    
                    gap_slots = []
                    for s in range(first + 1, last):
                        if s not in occupied_slots and s != lunch_slot:
                            gap_slots.append(s)
                    
                    if len(gap_slots) > 2:
                        issues.append({
                            "type": "CRITICAL_GAP",
                            "group": batch_name,
                            "day": day,
                            "slots": gap_slots,
                            "priority": 100 + len(gap_slots) * 10 # Higher gap = higher priority
                        })

    # 4. GROUP-level gap detector (GROUP_SPAN)
    for group_name, days_entries in group_day_entries.items():
        for day, entries in days_entries.items():
            if not entries:
                continue
            
            occupied_slots = set()
            for e in entries:
                start = e['start_slot']
                duration = e['duration']
                for s in range(start, start + duration):
                    occupied_slots.add(s)
            
            sorted_slots = sorted(list(occupied_slots))
            if len(sorted_slots) > 1:
                earliest = sorted_slots[0]
                latest = sorted_slots[-1]
                span = latest - earliest
                if span > 5:
                    issues.append({
                        "type": "CRITICAL_GAP",
                        "subtype": "GROUP_SPAN",
                        "group": group_name,
                        "day": day,
                        "slots": [earliest, latest],
                        "priority": span * 10
                    })

    # 3. WASTED_DAY (Group View: Only 1 batch lab, no theory)
    for group_name, days_entries in group_day_entries.items():
        for day, entries in days_entries.items():
            theory_entries = [e for e in entries if e['type'] == 'Theory']
            lab_entries = [e for e in entries if e['type'] == 'Lab']
            
            # Count unique lab subject/batch pairs to see if only one batch is active
            # If lab_entries exist but theory is 0
            if lab_entries and not theory_entries:
                active_batches = {e['batch'] for e in lab_entries}
                # Any day with labs but NO theory is a wasted day for the batches
                # that don't have their lab scheduled here
                issues.append({
                    "type": "WASTED_DAY",
                    "group": group_name,
                    "day": day,
                    "slots": [e['start_slot'] for e in lab_entries],
                    "priority": 80 + (3 - len(active_batches)) * 10
                })

    # NEW DETECTOR: ISOLATED_BATCH_DAY
    # For each batch, check if they have classes on a day but it's only 1 session (lab)
    for group_name, batches in group_to_batches.items():
        for batch_name in batches:
            for day in group_day_entries[group_name]:
                theory_entries = [e for e in group_day_entries[group_name][day] if e['type'] == 'Theory']
                batch_labs = [e for e in batch_day_entries[batch_name][day]]
                
                # Batch comes in ONLY for labs, no theory exists that day
                if batch_labs and not theory_entries:
                    total_hours = sum(e['duration'] for e in batch_labs)
                    if total_hours <= 2:  # Just one 2-hour lab block
                        issues.append({
                            "type": "WASTED_DAY",
                            "group": batch_name,  # Batch-level specificity
                            "day": day,
                            "slots": [e['start_slot'] for e in batch_labs],
                            "priority": 90  # Higher than group-level WASTED_DAY
                        })

    # 5. FACULTY_OVERLOAD
    faculty_loads = defaultdict(int)
    for entry in data:
        faculty_loads[entry['faculty']] += entry['workload']
        
    for faculty, load in faculty_loads.items():
        limit = faculty_capacities.get(faculty, 20)
        if load > limit:
            issues.append({
                "type": "FACULTY_OVERLOAD",
                "group": faculty, # Using group field for faculty name to fit schema
                "day": -1, # Not day-specific
                "slots": [],
                "priority": (load - limit) * 100 # Extremely high priority
            })

    # Sort by priority descending
    issues.sort(key=lambda x: x['priority'], reverse=True)

    # Deduplicate: if multiple batches in same group have same issue on same day
    final_filtered = []
    seen = set()
    for issue in issues:
        # Signature: type, subtype, group_id, day
        if issue['type'] == 'LATE_DAY':
            group_id = issue['group'] # Show per batch for late day
        else:
            parts = issue['group'].split('-')
            group_id = "-".join(parts[:2]) if len(parts) >= 2 else parts[0]
            
        sig = (issue['type'], issue.get('subtype'), group_id, issue['day'])
        if sig not in seen:
            seen.add(sig)
            final_filtered.append(issue)
            if len(final_filtered) >= 60:
                break

    return final_filtered

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python timetable_critic.py <path_to_json>")
        sys.exit(1)
    
    results = analyze_timetable(sys.argv[1])
    print(json.dumps(results, indent=2))
