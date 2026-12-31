import sqlite3

conn = sqlite3.connect("edutrack.db")

rows = conn.execute("""
    SELECT s.student_code, s.full_name,
           a.attendance_date, a.status
    FROM attendance a
    JOIN students s ON s.id = a.student_id
    WHERE s.student_code = ?
    ORDER BY a.attendance_date DESC
""", ("STU001",)).fetchall()

print("ATTENDANCE HISTORY")

for row in rows:
    print(row)

conn.close()