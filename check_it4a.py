import sqlite3
import json

conn = sqlite3.connect('nep_timetable_alpha.db')
cursor = conn.cursor()
cursor.execute("SELECT name, subjects_json FROM student_groups WHERE name='IT 4-A';")
row = cursor.fetchone()
if row:
    print(f"Group: {row[0]}")
    subjects = json.loads(row[1]) if row[1] else []
    for sub in subjects:
        cursor.execute("SELECT lab_credits FROM subjects WHERE name=?", (sub,))
        srow = cursor.fetchone()
        lab_c = srow[0] if srow else 0
        if int(lab_c) > 0:
            print(f"  - {sub} (Lab Credits: {lab_c})")
else:
    print("Not found")
conn.close()
