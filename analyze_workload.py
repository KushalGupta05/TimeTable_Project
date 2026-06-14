import sqlite3
import json

def analyze_workload():
    conn = sqlite3.connect('nep_timetable_alpha.db')
    cursor = conn.cursor()
    
    session_id = "0d50850b-e201-495a-a437-b13fff570268"
    
    cursor.execute('SELECT name, credits, lab_credits FROM subjects WHERE session_id=?', (session_id,))
    subj_data = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
    
    cursor.execute('SELECT name, subjects_json FROM student_groups WHERE session_id=?', (session_id,))
    groups = cursor.fetchall()
    
    subj_demand = {}
    total_demand = 0
    for g_name, s_json in groups:
        for s in json.loads(s_json):
            c, lc = subj_data.get(s, (0, 0))
            load = c + (lc * 3 * 2)
            subj_demand[s] = subj_demand.get(s, 0) + load
            total_demand += load
            
    cursor.execute('SELECT name, max_hours FROM faculty')
    facs = cursor.fetchall()
    total_cap = sum([(f[1] or 20) - 2 for f in facs])
    
    print(f"Overall Session Demand: {total_demand}h")
    print(f"Overall Faculty Capacity: {total_cap}h")
    
    if total_demand > total_cap:
        print("!!! TOTAL SESSION OVERLOAD: Not enough teachers for this many classes.")

analyze_workload()
