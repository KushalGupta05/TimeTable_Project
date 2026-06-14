import sqlite3

conn = sqlite3.connect('nep_timetable_alpha.db')
cursor = conn.cursor()
cursor.execute("SELECT name, credits, lab_credits FROM subjects;")
print("NAME | CREDITS | LAB_CREDITS")
for row in cursor.fetchall():
    print(f"{row[0]} | {row[1]} | {row[2]}")
conn.close()
