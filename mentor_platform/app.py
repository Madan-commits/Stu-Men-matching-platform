import re
from functools import wraps
import mysql.connector
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DB = dict(host="localhost", user="root", password="", database="mentor_db")


def q(sql, args=(), one=False, commit=False):
    """Run one SQL statement. Returns rows, one row, or lastrowid when commit=True."""
    con = mysql.connector.connect(**DB)
    cur = con.cursor(dictionary=True)
    cur.execute(sql, args)
    if commit:
        con.commit()
        res = cur.lastrowid
    else:
        res = cur.fetchone() if one else cur.fetchall()
    cur.close(); con.close()
    return res


def words(text):
    return {w for w in re.split(r"[,\s]+", (text or "").lower()) if len(w) > 1}


def progress(tasks):
    return round(100 * sum(t["status"] == "done" for t in tasks) / len(tasks)) if tasks else 0


def role_required(role):
    def deco(f):
        @wraps(f)
        def wrap(*a, **kw):
            if session.get("role") != role:
                flash("Please log in with the right account.", "error")
                return redirect(url_for("login"))
            return f(*a, **kw)
        return wrap
    return deco


# ---------- Public / auth ----------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        if f["role"] not in ("student", "mentor"):
            flash("Choose student or mentor.", "error")
        elif q("SELECT id FROM users WHERE email=%s", (f["email"],), one=True):
            flash("That email is already registered. Try logging in.", "error")
        else:
            uid = q("INSERT INTO users(name,email,password_hash,role) VALUES(%s,%s,%s,%s)",
                    (f["name"], f["email"], generate_password_hash(f["password"]), f["role"]), commit=True)
            table = "student_profiles" if f["role"] == "student" else "mentor_profiles"
            q(f"INSERT INTO {table}(user_id) VALUES(%s)", (uid,), commit=True)
            flash("Account created. Log in to continue.", "ok")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = q("SELECT * FROM users WHERE email=%s", (request.form["email"],), one=True)
        if u and check_password_hash(u["password_hash"], request.form["password"]):
            session.update(uid=u["id"], name=u["name"], role=u["role"])
            return redirect(url_for(u["role"]))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------- Student ----------
@app.route("/student")
@role_required("student")
def student():
    uid = session["uid"]
    prof = q("SELECT * FROM student_profiles WHERE user_id=%s", (uid,), one=True)
    asg = q("""SELECT a.*, u.name AS mentor_name FROM assignments a JOIN users u ON u.id=a.mentor_id
               WHERE a.student_id=%s AND a.status IN ('pending','active') LIMIT 1""", (uid,), one=True)
    tasks, mentors = [], []
    if asg:
        tasks = q("SELECT * FROM tasks WHERE assignment_id=%s ORDER BY id", (asg["id"],))
    elif prof and (prof["interests"] or prof["skills"] or prof["goals"]):
        terms = words(f"{prof['interests']} {prof['skills']} {prof['goals']}")
        mentors = q("""SELECT u.id,u.name,m.expertise,m.availability FROM users u
                       JOIN mentor_profiles m ON m.user_id=u.id WHERE m.expertise IS NOT NULL""")
        for m in mentors:
            m["score"] = len(terms & words(m["expertise"]))
        mentors.sort(key=lambda m: -m["score"])
    return render_template("student_dashboard.html", prof=prof, asg=asg, tasks=tasks,
                           mentors=mentors, pct=progress(tasks))


@app.route("/student/profile", methods=["POST"])
@role_required("student")
def student_profile():
    f = request.form
    q("UPDATE student_profiles SET interests=%s, skills=%s, goals=%s WHERE user_id=%s",
      (f["interests"], f["skills"], f["goals"], session["uid"]), commit=True)
    flash("Profile saved. Mentors are now ranked for you.", "ok")
    return redirect(url_for("student"))


@app.route("/student/request/<int:mentor_id>", methods=["POST"])
@role_required("student")
def request_mentor(mentor_id):
    q("INSERT INTO assignments(student_id,mentor_id) VALUES(%s,%s)", (session["uid"], mentor_id), commit=True)
    flash("Request sent. Your mentor will respond soon.", "ok")
    return redirect(url_for("student"))


@app.route("/student/task/<int:tid>", methods=["POST"])
@role_required("student")
def update_task(tid):
    q("""UPDATE tasks t JOIN assignments a ON a.id=t.assignment_id
         SET t.status=%s WHERE t.id=%s AND a.student_id=%s""",
      (request.form["status"], tid, session["uid"]), commit=True)
    return redirect(url_for("student"))


# ---------- Mentor ----------
@app.route("/mentor")
@role_required("mentor")
def mentor():
    uid = session["uid"]
    prof = q("SELECT * FROM mentor_profiles WHERE user_id=%s", (uid,), one=True)
    requests_ = q("""SELECT a.id, u.name, s.interests, s.skills, s.goals FROM assignments a
                     JOIN users u ON u.id=a.student_id JOIN student_profiles s ON s.user_id=u.id
                     WHERE a.mentor_id=%s AND a.status='pending'""", (uid,))
    students = q("""SELECT a.id, u.name FROM assignments a JOIN users u ON u.id=a.student_id
                    WHERE a.mentor_id=%s AND a.status='active'""", (uid,))
    for s in students:
        s["tasks"] = q("SELECT * FROM tasks WHERE assignment_id=%s ORDER BY id", (s["id"],))
        s["pct"] = progress(s["tasks"])
    return render_template("mentor_dashboard.html", prof=prof, requests=requests_, students=students)


@app.route("/mentor/profile", methods=["POST"])
@role_required("mentor")
def mentor_profile():
    f = request.form
    q("UPDATE mentor_profiles SET expertise=%s, availability=%s WHERE user_id=%s",
      (f["expertise"], f["availability"], session["uid"]), commit=True)
    flash("Profile saved.", "ok")
    return redirect(url_for("mentor"))


@app.route("/mentor/respond/<int:aid>/<action>", methods=["POST"])
@role_required("mentor")
def respond(aid, action):
    status = "active" if action == "accept" else "rejected"
    q("UPDATE assignments SET status=%s WHERE id=%s AND mentor_id=%s", (status, aid, session["uid"]), commit=True)
    return redirect(url_for("mentor"))


@app.route("/mentor/task/<int:aid>", methods=["POST"])
@role_required("mentor")
def add_task(aid):
    f = request.form
    q("""INSERT INTO tasks(assignment_id,goal,title)
         SELECT id,%s,%s FROM assignments WHERE id=%s AND mentor_id=%s""",
      (f["goal"], f["title"], aid, session["uid"]), commit=True)
    flash("Goal and task added.", "ok")
    return redirect(url_for("mentor"))


@app.route("/mentor/feedback/<int:tid>", methods=["POST"])
@role_required("mentor")
def feedback(tid):
    q("""UPDATE tasks t JOIN assignments a ON a.id=t.assignment_id
         SET t.feedback=%s WHERE t.id=%s AND a.mentor_id=%s""",
      (request.form["feedback"], tid, session["uid"]), commit=True)
    flash("Feedback sent.", "ok")
    return redirect(url_for("mentor"))


# ---------- Administrator ----------
@app.route("/admin")
@role_required("admin")
def admin():
    users = q("SELECT id,name,email,role FROM users WHERE role<>'admin' ORDER BY role,name")
    rows = q("""SELECT a.id, s.name AS student, m.name AS mentor, a.status,
                COUNT(t.id) AS total, SUM(t.status='done') AS done
                FROM assignments a JOIN users s ON s.id=a.student_id JOIN users m ON m.id=a.mentor_id
                LEFT JOIN tasks t ON t.assignment_id=a.id GROUP BY a.id ORDER BY a.id DESC""")
    for r in rows:
        r["pct"] = round(100 * (r["done"] or 0) / r["total"]) if r["total"] else 0
    stats = dict(students=sum(u["role"] == "student" for u in users),
                 mentors=sum(u["role"] == "mentor" for u in users),
                 active=sum(r["status"] == "active" for r in rows))
    return render_template("admin_dashboard.html", users=users, rows=rows, stats=stats)


@app.route("/admin/delete/<int:uid>", methods=["POST"])
@role_required("admin")
def delete_user(uid):
    q("DELETE FROM users WHERE id=%s AND role<>'admin'", (uid,), commit=True)
    flash("User removed.", "ok")
    return redirect(url_for("admin"))


if __name__ == "__main__":
    if not q("SELECT id FROM users WHERE role='admin'", one=True):
        q("INSERT INTO users(name,email,password_hash,role) VALUES('Administrator','admin@mentor.com',%s,'admin')",
          (generate_password_hash("admin123"),), commit=True)
    app.run(debug=True)
