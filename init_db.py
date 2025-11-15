import sqlite3
conn = sqlite3.connect('attendance.db')
c = conn.cursor()

c.execute('''
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL,
    student_name TEXT NOT NULL,
    class TEXT,
    login_purpose TEXT,
    login_time TEXT NOT NULL,
    logout_time TEXT,
    logout_remarks TEXT,
    extra_login_info TEXT,
    extra_logout_info TEXT
)
''')

conn.commit()
conn.close()
print("DB initialized: attendance.db")