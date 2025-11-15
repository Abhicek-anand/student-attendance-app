from flask import Flask, render_template, request, redirect, url_for, flash, make_response, g, send_file, session
import sqlite3
from datetime import datetime
import os
import io
import csv
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET', 'dev-secret-key')
DB_PATH = 'attendance.db'

ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASS = os.environ.get('ADMIN_PASS', 'password')  # change in production!

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            flash("Please login as admin to access that page.", "warning")
            return redirect(url_for('admin_login', next=request.path))
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip()
        student_name = request.form.get('student_name', '').strip()
        student_class = request.form.get('class', '').strip()
        purpose = request.form.get('purpose', '').strip()
        extra = request.form.get('extra_login_info', '').strip()

        if not student_id or not student_name:
            flash("Student ID and Name are required.", "danger")
            return redirect(url_for('login'))

        db = get_db()
        cur = db.cursor()
        login_time = datetime.utcnow().isoformat()
        cur.execute('''
            INSERT INTO sessions (student_id, student_name, class, login_purpose, login_time, extra_login_info)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (student_id, student_name, student_class, purpose, login_time, extra))
        db.commit()
        session_id = cur.lastrowid

        resp = make_response(redirect(url_for('logout')))
        resp.set_cookie('active_session_id', str(session_id), httponly=True, samesite='Lax')
        flash("Login recorded. Now please fill logout details when leaving.", "success")
        return resp

    return render_template('login.html')

@app.route('/logout', methods=['GET', 'POST'])
def logout():
    active = request.cookies.get('active_session_id')
    if request.method == 'POST':
        session_id = request.cookies.get('active_session_id') or request.form.get('session_id')
        if not session_id:
            flash("No active session found. Please login first or enter Session ID.", "danger")
            return redirect(url_for('login'))

        remarks = request.form.get('remarks', '').strip()
        extra_logout = request.form.get('extra_logout_info', '').strip()
        logout_time = datetime.utcnow().isoformat()

        db = get_db()
        cur = db.cursor()
        cur.execute('SELECT logout_time FROM sessions WHERE id = ?', (session_id,))
        row = cur.fetchone()
        if not row:
            flash("Session not found. Please login first.", "danger")
            return redirect(url_for('login'))
        if row['logout_time'] is not None:
            flash("This session is already logged out.", "warning")
            return redirect(url_for('index'))

        cur.execute('''
            UPDATE sessions
            SET logout_time = ?, logout_remarks = ?, extra_logout_info = ?
            WHERE id = ?
        ''', (logout_time, remarks, extra_logout, session_id))
        db.commit()

        resp = make_response(redirect(url_for('index')))
        resp.set_cookie('active_session_id', '', expires=0)
        flash("Logout recorded. Goodbye!", "success")
        return resp

    return render_template('logout.html', session_id=active)

def build_filter_query(args, for_count=False):
    filters = []
    params = []

    sid = args.get('student_id', '').strip()
    if sid:
        filters.append("student_id LIKE ?")
        params.append(f"%{sid}%")

    name = args.get('student_name', '').strip()
    if name:
        filters.append("student_name LIKE ?")
        params.append(f"%{name}%")

    cls = args.get('class', '').strip()
    if cls:
        filters.append("class LIKE ?")
        params.append(f"%{cls}%")

    date_from = args.get('date_from', '').strip()
    if date_from:
        filters.append("date(login_time) >= date(?)")
        params.append(date_from)

    date_to = args.get('date_to', '').strip()
    if date_to:
        filters.append("date(login_time) <= date(?)")
        params.append(date_to)

    active_only = args.get('active_only')
    if active_only == '1':
        filters.append("logout_time IS NULL")

    where_clause = ""
    if filters:
        where_clause = "WHERE " + " AND ".join(filters)
    if for_count:
        return where_clause, params
    else:
        limit = int(args.get('limit', 200))
        return where_clause + " ORDER BY login_time DESC LIMIT ?", params + [limit]

@app.route('/records')
@admin_required
def records():
    db = get_db()
    cur = db.cursor()
    where_clause, params = build_filter_query(request.args)
    query = f"SELECT * FROM sessions {where_clause}"
    cur.execute(query, params)
    rows = cur.fetchall()
    return render_template('records.html', rows=rows, filters=request.args)

@app.route('/export_csv')
@admin_required
def export_csv():
    db = get_db()
    cur = db.cursor()
    where_only, params = build_filter_query(request.args, for_count=True)
    query = f"SELECT * FROM sessions {where_only} ORDER BY login_time DESC"
    cur.execute(query, params)
    rows = cur.fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id','student_id','student_name','class','login_purpose','login_time','logout_time','logout_remarks','extra_login_info','extra_logout_info'])
    for r in rows:
        writer.writerow([
            r['id'], r['student_id'], r['student_name'], r['class'],
            r['login_purpose'], r['login_time'], r['logout_time'],
            r['logout_remarks'], r['extra_login_info'], r['extra_logout_info']
        ])
    output.seek(0)
    mem = io.BytesIO()
    mem.write(output.getvalue().encode('utf-8'))
    mem.seek(0)
    filename = f"attendance_export_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.csv"
    return send_file(mem, as_attachment=True, download_name=filename, mimetype='text/csv')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    next_url = request.args.get('next') or url_for('records')
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        if username == ADMIN_USER and password == ADMIN_PASS:
            session['admin_logged_in'] = True
            flash("Admin login successful.", "success")
            return redirect(request.form.get('next') or url_for('records'))
        else:
            flash("Invalid admin credentials.", "danger")
            return redirect(url_for('admin_login', next=next_url))
    return render_template('admin_login.html', next=next_url)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash("Admin logged out.", "info")
    return redirect(url_for('index'))

if __name__ == '__main__':
    if not os.path.exists(DB_PATH):
        import init_db
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)