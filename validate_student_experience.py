import json
from collections import defaultdict

def validate_experience(file_path):
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    groups = defaultdict(list)
    for s in data:
        groups[s['group']].append(s)
    
    days_labels = {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri"}
    
    print("="*60)
    print("STUDENT EXPERIENCE VALIDATION REPORT")
    print("="*60)
    
    for group_name in sorted(groups.keys()):
        # Year info
        import re
        match = re.search(r"(\d+)-", group_name)
        year = int(match.group(1)) if match else 0
        
        # Analyze cohorts (batches)
        batches = set(s['batch'] for s in groups[group_name] if s['batch'])
        cohorts = list(batches) if batches else [group_name]
        
        for cohort in sorted(cohorts):
            cohort_sessions = [s for s in groups[group_name] 
                              if s['batch'] == cohort or (not s['batch'] and cohort == group_name) or (not s['batch'] and cohort in batches)]
            
            # Special case: Theory sessions are common to all batches
            if cohort in batches:
                theory = [s for s in groups[group_name] if not s['batch']]
                cohort_sessions = [s for s in groups[group_name] if s['batch'] == cohort] + theory

            days_active = 0
            total_gaps = 0
            lunch_violations = 0
            
            day_stats = []
            for d in range(5):
                d_sessions = sorted([s for s in cohort_sessions if s['day'] == d], key=lambda x: x['start_slot'])
                if not d_sessions:
                    continue
                
                days_active += 1
                
                # Check Lunch (Slot 3 or 4)
                slots = set()
                for s in d_sessions:
                    for i in range(s['start_slot'], s['end_slot']):
                        slots.add(i)
                
                if 3 in slots and 4 in slots:
                    lunch_violations += 1
                
                # Check Gaps (excluding lunch)
                day_gaps = 0
                last_e = d_sessions[0]['end_slot']
                for s in d_sessions[1:]:
                    if s['start_slot'] > last_e:
                        gap_size = s['start_slot'] - last_e
                        # If gap is exactly lunch slot (3 or 4), we don't count it as "idle sitting"
                        # Actually, if both are free, it's a gap. If one is free, it's lunch.
                        # Let's count any non-lunch gap.
                        real_gap = 0
                        for gs in range(last_e, s['start_slot']):
                            if gs not in (3, 4):
                                real_gap += 1
                        day_gaps += real_gap
                    last_e = s['end_slot']
                total_gaps += day_gaps
                day_stats.append(f"{days_labels[d]}:{len(d_sessions)} sess")

            print(f"\nCohort: {cohort} (Year {year})")
            print(f"  Days used: {days_active}/5 | Gaps (non-lunch): {total_gaps}h")
            print(f"  Lunch Violations: {lunch_violations} days")
            print(f"  Schedule: {' | '.join(day_stats)}")
            
            # Judgment
            if year in (2, 4) and days_active > 4:
                print("  [!] COMPRESSION: Failed to fit in 4 days.")
            elif year in (2, 4) and days_active <= 4:
                print("  [✓] COMPRESSION: Success! 4-day week achieved.")
            
            if lunch_violations > 0:
                print(f"  [!] LUNCH: Missing lunch break on {lunch_violations} day(s).")
            else:
                print("  [✓] LUNCH: Guaranteed every day.")

            if total_gaps == 0:
                print("  [✓] COMPACTNESS: No idle gaps! Perfect.")
            else:
                print(f"  [!] COMPACTNESS: Found {total_gaps}h of idle time.")

if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else 'timetable_active_session.json'
    try:
        validate_experience(path)
    except FileNotFoundError:
        print(f"File {path} not found yet.")
