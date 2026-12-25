import os
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from flask import Flask, request, render_template_string, redirect, session, abort, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
DATABASE_URL = os.environ.get("DATABASE_URL")  # Neon (PostgreSQL); empty = local SQLite file
if DATABASE_URL:
    import psycopg
    DUPLICATE = psycopg.IntegrityError
else:
    DUPLICATE = sqlite3.IntegrityError

SERVICES = ["General checkup", "Dental", "Eye checkup", "Child care"]
TIMES = [f"{h}:00" for h in range(10, 18)]
NEPAL = timezone(timedelta(hours=5, minutes=45))
failed = {}  # wrong password attempts

def run(sql, args=()):
    db = psycopg.connect(DATABASE_URL) if DATABASE_URL else sqlite3.connect("booking.db")
    try:
        cur = db.execute(sql.replace("?", "%s") if DATABASE_URL else sql, args)
        rows = cur.fetchall() if cur.description else []
        db.commit()
        return rows
    finally:
        db.close()

run("CREATE TABLE IF NOT EXISTS users (phone TEXT PRIMARY KEY, name TEXT, password TEXT)")
run("CREATE TABLE IF NOT EXISTS visits (code TEXT PRIMARY KEY, phone TEXT, slot TEXT UNIQUE, service TEXT)")

PAGE = """
<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bandana Clinic</title>
<style>
  body { font-family: system-ui, sans-serif; background: #eef2ff; color: #1e1b4b; margin: 0; padding: 16px; }
  main { max-width: 440px; margin: auto; background: white; padding: 24px; border-radius: 16px; box-shadow: 0 8px 30px #0002; }
  input, select, button { font: inherit; padding: 10px; border-radius: 8px; border: 1px solid #c7d2fe; }
  input, select { width: 100%; box-sizing: border-box; margin-bottom: 10px; }
  button { background: #4f46e5; color: white; border: 0; cursor: pointer; }
  .times { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }
  .times input { position: absolute; opacity: 0; width: 1px; }
  .times span { display: block; text-align: center; padding: 8px 0; border: 1px solid #4f46e5; border-radius: 8px; }
  .times input:checked + span { background: #4f46e5; color: white; }
  .times input:focus-visible + span { outline: 3px solid #f59e0b; }
  .times input:disabled + span { border-color: #ddd; color: #aaa; text-decoration: line-through; }
  .msg { background: #d1fae5; padding: 10px; border-radius: 8px; }
  .item { border-bottom: 1px solid #e0e7ff; padding: 10px 0; }
  .item button { background: #dc2626; padding: 5px 10px; }
</style>
<main>
<h1>🏥 Bandana Clinic</h1>
<p><small>Demo project, not a real clinic. Do not enter real details or a password you use elsewhere.</small></p>
{% for m in get_flashed_messages() %}<p class="msg" role="status">{{ m }}</p>{% endfor %}
{% macro csrf() %}<input type="hidden" name="csrf" value="{{ session.csrf }}">{% endmacro %}

{% if session.user or session.admin %}
  <form method="post" action="/logout">{{ csrf() }}<button>Log out</button></form>
{% endif %}

{% if session.user %}
  <h2>Book an appointment</h2>
  <form method="get"><label>Date
    <input name="date" type="date" value="{{ day }}" min="{{ today }}" onchange="this.form.submit()"></label></form>
  <form method="post" action="/book">{{ csrf() }}
    <input type="hidden" name="date" value="{{ day }}">
    <div class="times">{% for t in times %}
      <label><input type="radio" name="time" value="{{ t }}" required {% if t not in free %}disabled{% endif %}><span>{{ t }}</span></label>
    {% endfor %}</div>
    <select name="service" aria-label="Service">{% for x in services %}<option>{{ x }}</option>{% endfor %}</select>
    <button>Book</button>
  </form>
  <h2>My appointments</h2>
{% elif session.admin %}
  <h2>All appointments</h2>
  <form method="get"><input name="q" value="{{ q }}" placeholder="Search name, phone or code"><button>Search</button></form>
{% else %}
  <h2>Log in</h2>
  <form method="post" action="/login">{{ csrf() }}
    <input name="phone" type="tel" placeholder="Phone (10 digits)" pattern="[0-9]{10}" required>
    <input name="password" type="password" placeholder="Password" required>
    <button>Log in</button></form>
  <h2>New patient? Register</h2>
  <form method="post" action="/register">{{ csrf() }}
    <input name="name" placeholder="Your name" maxlength="50" required>
    <input name="phone" type="tel" placeholder="Phone (10 digits)" pattern="[0-9]{10}" required>
    <input name="password" type="password" placeholder="New password (6+ characters)" minlength="6" required>
    <button>Register</button></form>
  <details><summary>Clinic staff</summary>
  <form method="post" action="/admin">{{ csrf() }}
    <input name="password" type="password" placeholder="Admin password" required>
    <button>Admin log in</button></form></details>
{% endif %}

{% for code, slot, service, name, phone in visits %}
  <div class="item"><b>{{ code }}</b> · {{ slot }}<br>{{ service }}{% if session.admin %}<br>{{ name }}, {{ phone }}{% endif %}
    <form method="post" action="/cancel/{{ code }}">{{ csrf() }}<button>Cancel</button></form></div>
{% else %}
  {% if session.user or session.admin %}<p>No appointments.</p>{% endif %}
{% endfor %}
</main>
"""

def now():
    return datetime.now(NEPAL).strftime("%Y-%m-%d %H:%M")

@app.before_request
def csrf_check():  # stops other websites from sending forms as you
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400)

def blocked(key):  # 5 wrong tries, then wait 5 minutes
    failed[key] = [t for t in failed.get(key, []) if time.time() - t < 300]
    return len(failed[key]) >= 5

@app.route("/")
def home():
    today = now()[:10]
    try:
        day = date.fromisoformat(request.args.get("date", "")).isoformat()
    except ValueError:
        day = today
    q = request.args.get("q", "").strip().lower()
    taken = {r[0] for r in run("SELECT slot FROM visits")}
    free = [t for t in TIMES if f"{day} {t}" > now() and f"{day} {t}" not in taken]
    sql = ("SELECT v.code, v.slot, v.service, u.name, u.phone FROM visits v "
           "JOIN users u ON u.phone = v.phone ")
    visits = []
    if session.get("user"):
        visits = run(sql + "WHERE v.phone = ? ORDER BY v.slot", (session["user"],))
    elif session.get("admin"):
        visits = [r for r in run(sql + "ORDER BY v.slot") if q in " ".join(r).lower()]
    return render_template_string(PAGE, day=day, today=today, free=free, times=TIMES,
                                  services=SERVICES, visits=visits, q=q)

def sign_in(**who):
    session.clear()
    session.update(who)

@app.route("/register", methods=["POST"])
def register():
    f = request.form
    if len(f["phone"]) != 10 or not f["phone"].isdigit() or len(f["password"]) < 6:
        flash("Check your phone number and password.")
        return redirect("/")
    try:
        run("INSERT INTO users VALUES (?, ?, ?)",
            (f["phone"], f["name"], generate_password_hash(f["password"])))
    except DUPLICATE:
        flash("This phone number already has an account.")
        return redirect("/")
    sign_in(user=f["phone"])
    flash("Account created.")
    return redirect("/")

@app.route("/login", methods=["POST"])
def login():
    phone = request.form["phone"]
    if blocked(phone):
        flash("Too many tries. Wait 5 minutes.")
        return redirect("/")
    row = run("SELECT password FROM users WHERE phone = ?", (phone,))
    if row and check_password_hash(row[0][0], request.form["password"]):
        sign_in(user=phone)
    else:
        failed[phone].append(time.time())
        flash("Wrong phone number or password.")
    return redirect("/")

@app.route("/admin", methods=["POST"])
def admin():
    typed = request.form["password"].encode()
    if blocked("admin"):
        flash("Too many tries. Wait 5 minutes.")
    elif ADMIN_PASSWORD and secrets.compare_digest(typed, ADMIN_PASSWORD.encode()):
        sign_in(admin=True)
    else:
        failed["admin"].append(time.time())
        flash("Wrong password.")
    return redirect("/")

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/")

@app.route("/book", methods=["POST"])
def book():
    if not session.get("user"):
        abort(403)
    f = request.form
    try:
        day = date.fromisoformat(f["date"]).isoformat()
    except ValueError:
        abort(400)
    slot = f"{day} {f.get('time', '')}"
    if f.get("time") not in TIMES or f["service"] not in SERVICES or slot <= now():
        flash("Please choose a future time.")
        return redirect("/")
    code = "BC-" + secrets.token_hex(3).upper()
    try:
        run("INSERT INTO visits VALUES (?, ?, ?, ?)", (code, session["user"], slot, f["service"]))
        flash(f"Booked! Your code is {code}")
    except DUPLICATE:
        flash("That time is already taken.")
    return redirect("/")

@app.route("/cancel/<code>", methods=["POST"])
def cancel(code):
    if session.get("admin"):
        run("DELETE FROM visits WHERE code = ?", (code,))
    elif session.get("user"):  # patients can cancel only their own
        run("DELETE FROM visits WHERE code = ? AND phone = ?", (code, session["user"]))
    else:
        abort(403)
    flash("Cancelled.")
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)