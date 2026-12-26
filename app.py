import math, pickle, sqlite3
from flask import Flask, g, render_template, request, redirect, url_for, abort, jsonify

app = Flask(__name__)
with open("model.pkl", "rb") as f:
    model = pickle.load(f)

# key, label, min, max, target, tip
FIELDS = [
    ("attendance", "Attendance %", 0, 100, 75, "Attend every class, track your percentage weekly and tell your teacher early about absences."),
    ("internal", "Internal marks (out of 100)", 0, 100, 50, "Revise after each class, solve old question papers and ask about weak topics."),
    ("assignment", "Assignment completion %", 0, 100, 80, "Start assignments the day they are given and keep a deadline list."),
    ("study_hours", "Study hours per day", 0, 16, 3, "Fix a daily slot, study in 25 to 45 minute blocks and keep your phone away."),
    ("previous", "Previous semester marks %", 0, 100, 60, "Go back over last semester's weak subjects, since they are the base for this one."),
]
CATEGORIES = ["Pass", "Needs Improvement", "Fail"]
PER_PAGE = 8

def db():
    if "db" not in g:
        g.db = sqlite3.connect("db.sqlite")
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.db.close()

def predict(values):
    return str(model.predict([values])[0])

def init_db():
    con = sqlite3.connect("db.sqlite")
    con.execute("""CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY, roll TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
        attendance REAL, internal REAL, assignment REAL, study_hours REAL,
        previous REAL, prediction TEXT)""")
    if not con.execute("SELECT 1 FROM students").fetchone():
        samples = [("S001", "Asha", 92, 81, 95, 4, 78), ("S002", "Rahul", 48, 30, 40, 1, 42),
                   ("S003", "Meena", 72, 55, 70, 2, 60), ("S004", "Kiran", 85, 68, 80, 3, 70)]
        for s in samples:
            con.execute("INSERT INTO students VALUES(NULL,?,?,?,?,?,?,?,?)", (*s, predict(s[2:])))
    con.commit()
    con.close()

def get_student(sid):
    return db().execute("SELECT * FROM students WHERE id=?", (sid,)).fetchone() or abort(404)

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    where, args = " WHERE (name LIKE ? OR roll LIKE ?)", [f"%{q}%", f"%{q}%"]
    if category in CATEGORIES:
        where += " AND prediction=?"
        args.append(category)
    total = db().execute("SELECT COUNT(*) FROM students" + where, args).fetchone()[0]
    pages = max(1, math.ceil(total / PER_PAGE))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)
    rows = db().execute("SELECT * FROM students" + where + " ORDER BY roll LIMIT ? OFFSET ?",
                        args + [PER_PAGE, (page - 1) * PER_PAGE]).fetchall()
    return render_template("index.html", rows=rows, q=q, category=category,
                           categories=CATEGORIES, page=page, pages=pages)

@app.route("/add", methods=["GET", "POST"])
@app.route("/edit/<int:sid>", methods=["GET", "POST"])
def save(sid=None):
    student = dict(get_student(sid)) if sid else {}
    error = None
    if request.method == "POST":
        student = request.form.to_dict()
        try:
            roll, name = student["roll"].strip().upper(), student["name"].strip()
            if not roll or not name:
                raise ValueError("Enter both roll number and name.")
            values = []
            for key, label, low, high, *_ in FIELDS:
                v = float(student[key])
                if not low <= v <= high:
                    raise ValueError(f"{label} must be between {low} and {high}.")
                values.append(v)
            row = [roll, name, *values, predict(values)]
            if sid:
                db().execute("""UPDATE students SET roll=?,name=?,attendance=?,internal=?,
                    assignment=?,study_hours=?,previous=?,prediction=? WHERE id=?""", row + [sid])
            else:
                db().execute("INSERT INTO students VALUES(NULL,?,?,?,?,?,?,?,?)", row)
            db().commit()
            return redirect(url_for("index", q=roll))
        except sqlite3.IntegrityError:
            error = "That roll number already exists. Use a different one."
        except ValueError as e:
            error = str(e)
    return render_template("form.html", s=student, fields=FIELDS, sid=sid, error=error)

@app.post("/delete/<int:sid>")
def delete(sid):
    db().execute("DELETE FROM students WHERE id=?", (sid,))
    db().commit()
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    counts = dict.fromkeys(CATEGORIES, 0)
    for r in db().execute("SELECT prediction, COUNT(*) n FROM students GROUP BY prediction"):
        counts[r["prediction"]] = r["n"]
    return render_template("dashboard.html", counts=counts, total=sum(counts.values()))

@app.route("/about")
def about():
    return render_template("about.html")

@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    msg = str(data.get("message", "")).lower()
    words = [w.strip("?.,!'") for w in msg.split()]
    words = [w[:-2] if w.endswith("'s") else w for w in words]
    student = None
    for r in db().execute("SELECT * FROM students"):
        if r["roll"].lower() in words or r["name"].lower() in words:
            student = r
            break

    if student and any(w in msg for w in ("why", "predict", "result", "improve", "how")):
        weak = [f for f in FIELDS if student[f[0]] < f[4]]
        lines = [f"{student['name']} ({student['roll']}) is predicted: {student['prediction']}."]
        if weak:
            lines.append("Areas below target:")
            lines += [f"- {f[1]}: {student[f[0]]:g} (target {f[4]}). {f[5]}" for f in weak]
        else:
            lines.append("All five values meet their targets.")
        return jsonify(reply="\n".join(lines))
    if "why" in msg:
        return jsonify(reply="Tell me the roll number, for example: Why was S002 predicted to fail?")
    for f, keys in zip(FIELDS, (["attend"], ["internal", "exam"], ["assignment"], ["study", "hour"], ["previous", "semester"])):
        if any(k in msg for k in keys):
            return jsonify(reply=f"{f[5]} Aim for at least {f[4]}.")
    return jsonify(reply="Ask me how to improve attendance, internal marks, assignments or study habits, or why a roll number got its result.")

init_db()
if __name__ == "__main__":
    app.run(debug=True)