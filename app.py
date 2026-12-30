
import os
import sqlite3
import secrets
from datetime import date
from flask import Flask, request, redirect, url_for, flash, render_template_string, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

# Keep the session-signing key stable between app restarts.
SECRET_KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".edutrack_secret")
if os.path.exists(SECRET_KEY_FILE):
    with open(SECRET_KEY_FILE, "r", encoding="utf-8") as key_file:
        app.secret_key = key_file.read().strip()
else:
    app.secret_key = secrets.token_hex(32)
    with open(SECRET_KEY_FILE, "w", encoding="utf-8") as key_file:
        key_file.write(app.secret_key)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "edutrack.db")


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_auth_db():
    def init_app_db():
    conn = get_db()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            guardian_name TEXT,
            guardian_phone TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            attendance_date TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id),
            UNIQUE(student_id, attendance_date)
        );

        CREATE TABLE IF NOT EXISTS followups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            followup_date TEXT NOT NULL,
            contact_method TEXT NOT NULL,
            notes TEXT NOT NULL,
            next_action TEXT,
            FOREIGN KEY (student_id) REFERENCES students(id)
        );
    """)

    conn.commit()
    conn.close()


init_app_db()
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


init_auth_db()


@app.before_request
def require_login():
    allowed_endpoints = {"login", "setup", "static"}
    if request.endpoint in allowed_endpoints:
        return None

    conn = get_db()
    user_exists = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    conn.close()

    if user_exists is None:
        return redirect(url_for("setup"))

    if not session.get("user_id"):
        return redirect(url_for("login"))

    return None


def risk_for(student_id):
    conn = get_db()
    rows = conn.execute("""
        SELECT status FROM attendance
        WHERE student_id = ?
        ORDER BY attendance_date DESC, id DESC
        LIMIT 30
    """, (student_id,)).fetchall()
    conn.close()

    if not rows:
        return "Not rated", 0

    attended = sum(1 for r in rows if r["status"] in ("Present", "Late"))
    percentage = round(attended / len(rows) * 100)

    if percentage < 60:
        level = "High"
    elif percentage < 75:
        level = "Medium"
    else:
        level = "Low"

    return level, percentage


def get_students():
    conn = get_db()
    students = conn.execute(
        "SELECT * FROM students ORDER BY id DESC"
    ).fetchall()
    conn.close()

    result = []
    for s in students:
        level, percentage = risk_for(s["id"])
        item = dict(s)
        item["risk"] = level
        item["percentage"] = percentage
        result.append(item)

    return result


BASE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} | EduTrack</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
body { background:#f3f6fa; font-family:Arial,sans-serif; color:#253247; }
.sidebar { background:#17365d; min-height:100vh; padding:25px 15px; }
.brand { color:white; font-size:25px; font-weight:bold; margin-bottom:30px; }
.sidebar a { display:block; color:#dce6f1; text-decoration:none; padding:12px 14px; border-radius:7px; margin-bottom:7px; }
.sidebar a:hover { background:#31577f; color:white; }
.main { padding:30px; }
.topbar { background:white; padding:18px 22px; border-radius:12px; margin-bottom:25px; box-shadow:0 2px 8px #0000000a; }
.card { border:0; border-radius:12px; box-shadow:0 2px 12px #0000000a; }
.stat { font-size:29px; font-weight:bold; color:#17365d; }
.table { vertical-align:middle; }
.btn-primary { background:#1f4e79; border-color:#1f4e79; }
.btn-primary:hover { background:#17365d; }
footer { text-align:center; color:#718096; padding:25px; margin-top:35px; }
.badge-high { background:#dc3545; }
.badge-medium { background:#ffc107; color:#222; }
.badge-low { background:#198754; }
</style>
</head>
<body>
<div class="container-fluid">
<div class="row">
<aside class="col-md-2 sidebar">
<div class="brand">EduTrack</div>
<a href="{{ url_for('dashboard') }}">⌂ Dashboard</a>
<a href="{{ url_for('students') }}">♙ Students</a>
<a href="{{ url_for('attendance') }}">✓ Attendance</a>
<a href="{{ url_for('followups') }}">☎ Follow-ups</a>
<a href="{{ url_for('reports') }}">▤ Reports</a>
</aside>
<main class="col-md-10 main">
<div class="topbar d-flex justify-content-between align-items-center">
<div><h4 class="mb-0">{{ title }}</h4><small class="text-muted">School Dropout Tracking and Follow-up System</small></div>
<div class="d-flex align-items-center gap-3">
<span>{{ today }}</span>
<form method="POST" action="{{ url_for('logout') }}" class="m-0">
<button type="submit" class="btn btn-sm btn-outline-primary">Logout</button>
</form>
</div>
</div>
{% with messages = get_flashed_messages() %}
{% if messages %}
{% for message in messages %}
<div class="alert alert-info">{{ message }}</div>
{% endfor %}
{% endif %}
{% endwith %}
{{ content|safe }}
<footer>
<strong>EduTrack – Student Support System</strong><br>
Designed &amp; Developed by Sidra Kulsum<br>
Supporting students, building brighter futures.
</footer>
</main>
</div>
</div>
</body>
</html>
"""


def page(title, body, **kwargs):
    content = render_template_string(body, **kwargs)
    return render_template_string(
        BASE, title=title, content=content, today=date.today().isoformat()
    )


AUTH_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ heading }} | EduTrack</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
body { background:#f3f6fa; font-family:Arial,sans-serif; color:#253247; }
.auth-card { max-width:440px; margin:8vh auto; border:0; border-radius:14px; box-shadow:0 4px 20px #00000012; }
.btn-primary { background:#1f4e79; border-color:#1f4e79; }
</style>
</head>
<body>
<div class="container">
<div class="card auth-card p-4 p-md-5">
<h2 class="mb-2 text-center">EduTrack</h2>
<p class="text-muted text-center mb-4">School Dropout Tracking and Follow-up System</p>
<h4 class="mb-3">{{ heading }}</h4>
{% with messages = get_flashed_messages() %}
{% for message in messages %}
<div class="alert alert-info">{{ message }}</div>
{% endfor %}
{% endwith %}
{{ form_html|safe }}
<p class="text-muted small text-center mt-4 mb-0">Designed &amp; Developed by Sidra Kulsum</p>
</div>
</div>
</body>
</html>
"""


@app.route("/setup", methods=["GET", "POST"])
def setup():
    conn = get_db()
    user_exists = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    conn.close()

    if user_exists:
        return redirect(url_for("login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not password:
            flash("Please enter a username and password.")
        elif len(password) < 8:
            flash("Use a password with at least 8 characters.")
        elif password != confirm_password:
            flash("The passwords do not match.")
        else:
            conn = get_db()
            try:
                cursor = conn.execute(
                    "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), date.today().isoformat())
                )
                conn.commit()
                session.clear()
                session["user_id"] = cursor.lastrowid
                session["username"] = username
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("That username already exists. Choose another one.")
            finally:
                conn.close()

    form_html = """
    <form method="POST">
      <div class="mb-3">
        <label class="form-label">Create admin username</label>
        <input class="form-control" name="username" required autocomplete="username">
      </div>
      <div class="mb-3">
        <label class="form-label">Create password (at least 8 characters)</label>
        <input class="form-control" type="password" name="password" required minlength="8" autocomplete="new-password">
      </div>
      <div class="mb-3">
        <label class="form-label">Confirm password</label>
        <input class="form-control" type="password" name="confirm_password" required minlength="8" autocomplete="new-password">
      </div>
      <button class="btn btn-primary w-100" type="submit">Create Admin Account</button>
    </form>
    """
    return render_template_string(AUTH_PAGE, heading="First-time Setup", form_html=form_html)


@app.route("/login", methods=["GET", "POST"])
def login():
    conn = get_db()
    user_exists = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    if user_exists is None:
        conn.close()
        return redirect(url_for("setup"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))

        flash("Incorrect username or password.")
    else:
        conn.close()

    form_html = """
    <form method="POST">
      <div class="mb-3">
        <label class="form-label">Username</label>
        <input class="form-control" name="username" required autocomplete="username">
      </div>
      <div class="mb-3">
        <label class="form-label">Password</label>
        <input class="form-control" type="password" name="password" required autocomplete="current-password">
      </div>
      <button class="btn btn-primary w-100" type="submit">Login</button>
    </form>
    """
    return render_template_string(AUTH_PAGE, heading="Admin Login", form_html=form_html)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("login"))


@app.route("/")
def dashboard():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    present = conn.execute("""
        SELECT COUNT(*) FROM attendance
        WHERE attendance_date=? AND status IN ('Present','Late')
    """, (date.today().isoformat(),)).fetchone()[0]
    absent = conn.execute("""
        SELECT COUNT(*) FROM attendance
        WHERE attendance_date=? AND status='Absent'
    """, (date.today().isoformat(),)).fetchone()[0]
    followup_count = conn.execute(
        "SELECT COUNT(*) FROM followups"
    ).fetchone()[0]
    conn.close()

    students_list = get_students()
    high = sum(1 for s in students_list if s["risk"] == "High")
    medium = sum(1 for s in students_list if s["risk"] == "Medium")
    low = sum(1 for s in students_list if s["risk"] == "Low")

    body = """
    <div class="row g-3 mb-4">
      {% for label,value in stats %}
      <div class="col-md-3">
        <div class="card p-4">
          <div class="text-muted">{{ label }}</div>
          <div class="stat">{{ value }}</div>
        </div>
      </div>
      {% endfor %}
    </div>
    <div class="card p-4">
      <h5>Student Risk Overview</h5>
      <div class="row mt-3">
        <div class="col-md-4"><h3 class="text-danger">{{ high }}</h3>High Risk</div>
        <div class="col-md-4"><h3 class="text-warning">{{ medium }}</h3>Medium Risk</div>
        <div class="col-md-4"><h3 class="text-success">{{ low }}</h3>Low Risk</div>
      </div>
      <p class="text-muted mt-3 mb-0">Risk is estimated using the latest 30 attendance records. Students without attendance records are not rated.</p>
    </div>
    <div class="card p-4 mt-4">
      <h5>Recent Students</h5>
      <div class="table-responsive">
      <table class="table">
      <tr><th>Student ID</th><th>Name</th><th>Class</th><th>Attendance</th><th>Risk</th></tr>
      {% for s in students %}
      <tr><td>{{ s.student_code }}</td><td>{{ s.full_name }}</td>
      <td>{{ s.class_name }}</td><td>{{ s.percentage }}%</td>
      <td>{{ s.risk }}</td></tr>
      {% else %}
      <tr><td colspan="5">No students added yet.</td></tr>
      {% endfor %}
      </table></div>
    </div>
    """
    return page("Dashboard", body,
                stats=[("Total Students", total), ("Present Today", present),
                       ("Absent Today", absent), ("Follow-ups Logged", followup_count)],
                high=high, medium=medium, low=low, students=students_list)


@app.route("/students", methods=["GET", "POST"])
def students():
    if request.method == "POST":
        code = request.form.get("student_code", "").strip()
        name = request.form.get("full_name", "").strip()
        class_name = request.form.get("class_name", "").strip()
        guardian = request.form.get("guardian_name", "").strip()
        phone = request.form.get("guardian_phone", "").strip()

        if not code or not name or not class_name:
            flash("Student ID, name and class are required.")
        else:
            conn = get_db()
            try:
                conn.execute("""
                    INSERT INTO students
                    (student_code, full_name, class_name, guardian_name,
                     guardian_phone, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (code, name, class_name, guardian, phone,
                      date.today().isoformat()))
                conn.commit()
                flash("Student added successfully.")
            except sqlite3.IntegrityError:
                flash("That student ID already exists.")
            finally:
                conn.close()
        return redirect(url_for("students"))

    body = """
    <div class="card p-4 mb-4">
    <h5>Add New Student</h5>
    <form method="POST" class="row g-3">
      <div class="col-md-4"><label class="form-label">Student ID *</label><input class="form-control" name="student_code" required></div>
      <div class="col-md-4"><label class="form-label">Full Name *</label><input class="form-control" name="full_name" required></div>
      <div class="col-md-4"><label class="form-label">Class *</label><input class="form-control" name="class_name" required></div>
      <div class="col-md-6"><label class="form-label">Guardian Name</label><input class="form-control" name="guardian_name"></div>
      <div class="col-md-6"><label class="form-label">Guardian Phone</label><input class="form-control" name="guardian_phone"></div>
      <div class="col-12"><button class="btn btn-primary">Add Student</button></div>
    </form></div>
    <div class="card p-4">
    <h5>Student Records</h5>
    <div class="table-responsive"><table class="table">
    <tr><th>ID</th><th>Name</th><th>Class</th><th>Guardian</th><th>Phone</th><th>Attendance</th><th>Risk</th><th>Action</th></tr>
    {% for s in students %}
    <tr>
    <td>{{ s.student_code }}</td><td>{{ s.full_name }}</td><td>{{ s.class_name }}</td>
    <td>{{ s.guardian_name }}</td><td>{{ s.guardian_phone }}</td>
    <td>{{ s.percentage }}%</td><td>{{ s.risk }}</td>
    <td>
      <a class="btn btn-sm btn-outline-primary" href="{{ url_for('edit_student', student_id=s.id) }}">Edit</a>
      <form method="POST" action="{{ url_for('delete_student', student_id=s.id) }}" class="d-inline" onsubmit="return confirm('Delete this student and related records?')">
      <button class="btn btn-sm btn-outline-danger">Delete</button></form>
    </td></tr>
    {% else %}
    <tr><td colspan="8">No students found.</td></tr>
    {% endfor %}
    </table></div></div>
    """
    return page("Students", body, students=get_students())


@app.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
def edit_student(student_id):
    conn = get_db()
    student = conn.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone()

    if student is None:
        conn.close()
        flash("Student not found.")
        return redirect(url_for("students"))

    if request.method == "POST":
        conn.execute("""
            UPDATE students SET student_code=?, full_name=?, class_name=?,
            guardian_name=?, guardian_phone=? WHERE id=?
        """, (
            request.form.get("student_code", "").strip(),
            request.form.get("full_name", "").strip(),
            request.form.get("class_name", "").strip(),
            request.form.get("guardian_name", "").strip(),
            request.form.get("guardian_phone", "").strip(),
            student_id
        ))
        conn.commit()
        conn.close()
        flash("Student details updated.")
        return redirect(url_for("students"))

    conn.close()
    body = """
    <div class="card p-4">
    <h5>Edit Student</h5>
    <form method="POST" class="row g-3">
    <div class="col-md-4"><label class="form-label">Student ID</label><input class="form-control" name="student_code" value="{{ s.student_code }}" required></div>
    <div class="col-md-4"><label class="form-label">Full Name</label><input class="form-control" name="full_name" value="{{ s.full_name }}" required></div>
    <div class="col-md-4"><label class="form-label">Class</label><input class="form-control" name="class_name" value="{{ s.class_name }}" required></div>
    <div class="col-md-6"><label class="form-label">Guardian Name</label><input class="form-control" name="guardian_name" value="{{ s.guardian_name }}"></div>
    <div class="col-md-6"><label class="form-label">Guardian Phone</label><input class="form-control" name="guardian_phone" value="{{ s.guardian_phone }}"></div>
    <div class="col-12"><button class="btn btn-primary">Save Changes</button> <a href="{{ url_for('students') }}" class="btn btn-secondary">Cancel</a></div>
    </form></div>
    """
    return page("Edit Student", body, s=student)


@app.route("/students/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    conn = get_db()
    conn.execute("DELETE FROM students WHERE id=?", (student_id,))
    conn.commit()
    conn.close()
    flash("Student and related records deleted.")
    return redirect(url_for("students"))


@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    conn = get_db()
    student_list = conn.execute(
        "SELECT id, student_code, full_name FROM students ORDER BY full_name"
    ).fetchall()

    if request.method == "POST":
        student_id = request.form.get("student_id")
        attendance_date = request.form.get("attendance_date")
        status = request.form.get("status")

        if not student_id or not attendance_date or status not in ("Present", "Absent", "Late"):
            flash("Please complete all attendance fields.")
        else:
            conn.execute("""
                INSERT INTO attendance (student_id, attendance_date, status)
                VALUES (?, ?, ?)
                ON CONFLICT(student_id, attendance_date)
                DO UPDATE SET status=excluded.status
            """, (student_id, attendance_date, status))
            conn.commit()
            flash("Attendance saved successfully.")

        conn.close()
        return redirect(url_for("attendance"))

    history = conn.execute("""
        SELECT a.id, s.student_code, s.full_name,
               a.attendance_date, a.status
        FROM attendance a JOIN students s ON s.id=a.student_id
        ORDER BY a.attendance_date DESC, a.id DESC
    """).fetchall()
    conn.close()

    body = """
    <div class="card p-4 mb-4">
    <h5>Mark Attendance</h5>
    {% if students %}
    <form method="POST" class="row g-3">
    <div class="col-md-4"><label class="form-label">Student</label>
    <select class="form-select" name="student_id" required>
    <option value="">Select Student</option>
    {% for s in students %}<option value="{{ s.id }}">{{ s.student_code }} - {{ s.full_name }}</option>{% endfor %}
    </select></div>
    <div class="col-md-3"><label class="form-label">Date</label><input type="date" class="form-control" name="attendance_date" value="{{ today }}" required></div>
    <div class="col-md-3"><label class="form-label">Status</label>
    <select class="form-select" name="status"><option>Present</option><option>Absent</option><option>Late</option></select></div>
    <div class="col-md-2 d-flex align-items-end"><button class="btn btn-primary w-100">Save</button></div>
    </form>
    {% else %}<p>Add a student before marking attendance.</p>{% endif %}
    </div>
    <div class="card p-4"><h5>Attendance History</h5>
    <div class="table-responsive"><table class="table">
    <tr><th>Student ID</th><th>Name</th><th>Date</th><th>Status</th></tr>
    {% for a in history %}
    <tr><td>{{ a.student_code }}</td><td>{{ a.full_name }}</td><td>{{ a.attendance_date }}</td><td>{{ a.status }}</td></tr>
    {% else %}<tr><td colspan="4">No attendance records.</td></tr>{% endfor %}
    </table></div></div>
    """
    return page("Attendance", body, students=student_list,
                history=history, today=date.today().isoformat())


@app.route("/followups", methods=["GET", "POST"])
def followups():
    conn = get_db()
    student_list = conn.execute(
        "SELECT id, student_code, full_name FROM students ORDER BY full_name"
    ).fetchall()

    if request.method == "POST":
        student_id = request.form.get("student_id")
        followup_date = request.form.get("followup_date")
        method = request.form.get("contact_method")
        notes = request.form.get("notes", "").strip()
        next_action = request.form.get("next_action", "").strip()

        if not student_id or not followup_date or not method or not notes:
            flash("Please fill in the required follow-up details.")
        else:
            conn.execute("""
                INSERT INTO followups
                (student_id, followup_date, contact_method, notes, next_action)
                VALUES (?, ?, ?, ?, ?)
            """, (student_id, followup_date, method, notes, next_action))
            conn.commit()
            flash("Follow-up recorded successfully.")

        conn.close()
        return redirect(url_for("followups"))

    history = conn.execute("""
        SELECT f.*, s.student_code, s.full_name
        FROM followups f JOIN students s ON s.id=f.student_id
        ORDER BY f.followup_date DESC, f.id DESC
    """).fetchall()
    conn.close()

    body = """
    <div class="card p-4 mb-4"><h5>Record Follow-up</h5>
    {% if students %}
    <form method="POST" class="row g-3">
    <div class="col-md-4"><label class="form-label">Student</label>
    <select class="form-select" name="student_id" required>
    <option value="">Select Student</option>
    {% for s in students %}<option value="{{ s.id }}">{{ s.student_code }} - {{ s.full_name }}</option>{% endfor %}
    </select></div>
    <div class="col-md-3"><label class="form-label">Date</label><input type="date" name="followup_date" class="form-control" value="{{ today }}" required></div>
    <div class="col-md-5"><label class="form-label">Contact Method</label>
    <select class="form-select" name="contact_method"><option>In person</option><option>Phone call</option><option>SMS</option><option>Email</option><option>Home visit</option></select></div>
    <div class="col-md-6"><label class="form-label">Notes</label><textarea name="notes" class="form-control" rows="3" required></textarea></div>
    <div class="col-md-6"><label class="form-label">Next Action</label><textarea name="next_action" class="form-control" rows="3"></textarea></div>
    <div class="col-12"><button class="btn btn-primary">Save Follow-up</button></div>
    </form>
    {% else %}<p>Add a student before recording a follow-up.</p>{% endif %}
    </div>
    <div class="card p-4"><h5>Follow-up History</h5>
    <div class="table-responsive"><table class="table">
    <tr><th>Date</th><th>Student</th><th>Method</th><th>Notes</th><th>Next Action</th></tr>
    {% for f in history %}
    <tr><td>{{ f.followup_date }}</td><td>{{ f.full_name }} ({{ f.student_code }})</td>
    <td>{{ f.contact_method }}</td><td>{{ f.notes }}</td><td>{{ f.next_action }}</td></tr>
    {% else %}<tr><td colspan="5">No follow-ups recorded.</td></tr>{% endfor %}
    </table></div></div>
    """
    return page("Follow-ups", body, students=student_list,
                history=history, today=date.today().isoformat())


@app.route("/reports")
def reports():
    students_list = get_students()
    high = sum(1 for s in students_list if s["risk"] == "High")
    medium = sum(1 for s in students_list if s["risk"] == "Medium")
    low = sum(1 for s in students_list if s["risk"] == "Low")
    not_rated = sum(1 for s in students_list if s["risk"] == "Not rated")

    body = """
    <div class="row g-3 mb-4">
    {% for label,value in stats %}
    <div class="col-md-3"><div class="card p-4">
    <div class="text-muted">{{ label }}</div><div class="stat">{{ value }}</div>
    </div></div>{% endfor %}
    </div>
    <div class="card p-4"><h5>Student Attendance and Risk Report</h5>
    <div class="table-responsive"><table class="table">
    <tr><th>Student ID</th><th>Name</th><th>Class</th><th>Attendance</th><th>Risk Level</th></tr>
    {% for s in students %}
    <tr><td>{{ s.student_code }}</td><td>{{ s.full_name }}</td>
    <td>{{ s.class_name }}</td><td>{{ s.percentage }}%</td>
    <td>{{ s.risk }}</td></tr>
    {% else %}<tr><td colspan="5">No student records available.</td></tr>{% endfor %}
    </table></div>
    <p class="text-muted mt-3">Risk is based on the latest 30 recorded attendance entries. Present and Late count as attended. These are demonstration thresholds, not a validated prediction model.</p>
    </div>
    """
    return page("Reports", body, students=students_list,
                stats=[("High Risk", high), ("Medium Risk", medium),
                       ("Low Risk", low), ("Not Rated", not_rated)])


if __name__ == "__main__":
    app.run(debug=True)
