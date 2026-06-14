import sys
import sqlite3
import json

sys.path.insert(0, r"D:\SIH-DEMO\Demo\output_quick")
from nep_timetable_api.faculty_priority import calculate_priority_order

def main():
    conn = sqlite3.connect(r"D:\SIH-DEMO\Demo\output_quick\nep_timetable_alpha.db")
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM faculty LIMIT 10").fetchall()

    faculty_list = []
    for row in rows:
        fac = dict(row)
        try:
            fac['subjects'] = json.loads(fac.get('qualified_subjects_json', '[]'))
        except:
            fac['subjects'] = []
        
        fac['max_hours'] = fac.get('max_hours') or 20
        fac['current_load'] = 0 
        faculty_list.append(fac)

    conn.close()

    sorted_faculty = calculate_priority_order(faculty_list)

    print("--- Faculty Priority Order Output ---")
    for f in sorted_faculty:
        subjects_count = len(f['subjects'])
        # compute priority score just for display
        score = 0
        hours_remaining = f['max_hours'] - f['current_load']
        if subjects_count == 1:
            score = 1000
        elif hours_remaining < 8:
            score = 500
        else:
            score = hours_remaining * subjects_count
            
        print(f"Name: {f['name']} | Subjects: {subjects_count} | Max Hrs: {f['max_hours']} | Calculated Priority Score: {score}")

if __name__ == "__main__":
    main()
