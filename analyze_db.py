import sqlite3
import json

def analyze():
    conn = sqlite3.connect('nep_timetable_alpha.db')
    c = conn.cursor()
    
    # Target session
    session_id = "0d50850b-e201-495a-a437-b13fff570268"
    
    print(f"--- Analyzing Session: {session_id} ---")
    
    c.execute('SELECT name, subjects_json FROM student_groups WHERE session_id=?', (session_id,))
    groups = c.fetchall()
    
    subj_demand = {}
    for g_name, s_json in groups:
        for s in json.loads(s_json):
            subj_demand[s] = subj_demand.get(s, 0) + 3
            
    c.execute('SELECT name, qualified_subjects_json, max_hours FROM faculty')
    facs = c.fetchall()
    
    bottlenecks = []
    for s, demand in subj_demand.items():
        qual = [f for f in facs if s in json.loads(f[1])]
        total_cap = sum([(f[2] or 20) - 2 for f in qual]) # -2 for reserved hours
        if demand > total_cap:
            bottlenecks.append((s, demand, len(qual), total_cap))
            
    if bottlenecks:
        print("\nCRITICAL BOTTLENECKS (Demand > Capacity):")
        for s, d, n, c_total in bottlenecks:
            print(f"  - {s}: Needs {d}h but {n} teachers only provide {c_total}h")
    else:
        print("\nNo subject-level bottlenecks found.")

    # Check rooms
    c.execute('SELECT name, room_type, capacity FROM rooms WHERE room_type="Theory"')
    rooms = c.fetchall()
    print(f"\nTheory Rooms available: {len(rooms)}")
    total_slots = len(rooms) * 5 * 7 # 5 days, 7 teaching slots
    total_demand = sum(subj_demand.values())
    print(f"Total Theory Demand: {total_demand}h")
    print(f"Total Room Capacity: {total_slots}h")
    
    if total_demand > total_slots:
        print("!!! OVER CAPACITY: Too many classes for these rooms.")

analyze()
