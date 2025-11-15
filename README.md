# Student Attendance App (with Admin Login)

This is a Flask + SQLite app where students can record login and logout.
Admins can view records and export CSV after logging in.

## Admin credentials
Default admin username/password are: admin/password
**Change them before public use** by setting environment variables:
- ADMIN_USER
- ADMIN_PASS
- FLASK_SECRET

## Quick local run
1. python -m venv venv
2. source venv/bin/activate  (or venv\Scripts\activate on Windows)
3. pip install -r requirements.txt
4. python init_db.py
5. export ADMIN_USER=admin
   export ADMIN_PASS=password
   export FLASK_SECRET="some-secret"
6. python app.py
7. Open http://127.0.0.1:5000

## Deploy on Render
Follow earlier instructions and in Render set environment variables:
- ADMIN_USER
- ADMIN_PASS
- FLASK_SECRET