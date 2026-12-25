import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from flask import Flask, request, render_template_string, redirect, session, abort

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)  # signs the login cookie
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # other sites cannot use your login

# The password is NOT written in the code, because the code is public on GitHub
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

SERVICES = ["General checkup", "Dental", "Eye checkup", "Child care"]
TIMES = ["10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00"]
NEPAL = timezone(timedelta(hours=5, minutes=45))  # the server clock is not Nepal time

PAGE = """
<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Himal Demo Clinic</title>
<style>
  body { font-family: system-ui, sans-serif; background: #eef2ff; color: #1e1b4b; margin: 0; padding: 24px; }
  main { max-width: 440px; margin: auto; background: white; padding: 28px; border-radius: 16px; box-shadow: 0 8px 30px #0002; }
  h1 { margin-top: 0; font-size: 1.6rem; }
  h2 { font-size: 1.15rem; margin-top: 28px; }
  input, button { font: inherit; padding: 10px 12px; border-radius: 8px; }
  input { width: 100%; box-sizing: border-box; margin-bottom: 10px; border: 1px solid #c7d2fe; }
  button { background: #4f46e5; color: white; border: 0; cursor: pointer; }
  button:hover { background: #3730a3; }
  ul { list-style: none; padding: 0; }
  li { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; border-bottom: 1px solid #e0e7ff; }
  li form { margin: 0; }
  li button { background: #dc2626; padding: 6px 10px; }
  select { font: inherit; width: 100%; padding: 10px; margin-bottom: 10px; border-radius: 8px; }
  .times { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }
  .times input { position: absolute; opacity: 0; width: 1px; }
  .times span { display: block; text-align: center; padding: 8px 0; border: 1px solid #4f46e5; border-radius: 8px; cursor: pointer; }
  .times input:checked + span { background: #4f46e5; color: white; }
  .times input:focus-visible + span { outline: 3px solid #f59e0b; }
  .times input:disabled + span { border-color: #ddd; color: #aaa; text-decoration: line-through; cursor: not-allowed; }
  .msg { font-weight: bold; color: #047857; }
</style>
<main>
<h1>🏥 Himal Demo Clinic</h1>
<p>Book an appointment. Open 10:00 to 18:00.</p>
<p><small>This is a demo project, not a real clinic. Please do not enter real details.</small></p>
<p class="msg" role="status">{{ message }}</p>
<form method="get">
  <label>1. Choose a date
    <input name="date" type="date" value="{{ day }}" min="{{ today }}" onchange="this.form.submit()" required></label>
</form>
<form method="post">
  <input type="hidden" name="date" value="{{ day }}">
  <p>2. Choose a time</p>
  <div class="times">{% for t in times %}
    <label><input type="radio" name="time" value="{{ t }}" required {% if t not in free %}disabled{% endif %}><span>{{ t }}</span></label>
  {% endfor %}</div>
  <p>3. Your details</p>
  <select name="service" aria-label="Service">{% for x in services %}<option>{{ x }}</option>{% endfor %}</select>
  <input name="name" placeholder="Your name" maxlength="50" required>
  <input name="phone" type="tel" placeholder="Phone (10 digits)" pattern="[0-9]{10}" required>
  <button>Book</button>
</form>

{% if session.admin %}
  <h2>All bookings</h2>
  <ul>{% for id, name, slot, service, phone in bookings %}
    <li><span>{{ slot }} - {{ name }}<br><small>{{ service }}, {{ phone }}</small></span>
      <form method="post" action="/cancel/{{ id }}"><button>Cancel</button></form>
    </li>
  {% endfor %}</ul>
  <form method="post" action="/logout"><button>Log out</button></form>
{% else %}
  <h2>Admin login</h2>
  <form method="post" action="/login">
    <input name="password" type="password" placeholder="Password" required>
    <button>Log in</button>
  </form>
{% endif %}
</main>
"""

def get_db():
    db = sqlite3.connect("booking.db")
    db.execute("CREATE TABLE IF NOT EXISTS appointment "
               "(name TEXT, slot TEXT UNIQUE, service TEXT, phone TEXT)")
    return db

def now():
    return datetime.now(NEPAL).strftime("%Y-%m-%d %H:%M")

def show(message="", day=""):
    today = now()[:10]
    try:
        day = date.fromisoformat(day).isoformat()
    except ValueError:
        day = today
    db = get_db()
    taken = {row[0] for row in db.execute("SELECT slot FROM appointment")}
    free = [t for t in TIMES if f"{day} {t}" > now() and f"{day} {t}" not in taken]
    bookings = []
    if session.get("admin"):  # only the admin gets names and phone numbers
        bookings = db.execute("SELECT rowid, name, slot, service, phone "
                              "FROM appointment ORDER BY slot").fetchall()
    db.close()
    return render_template_string(PAGE, message=message, day=day, today=today, free=free,
                                  times=TIMES, services=SERVICES, bookings=bookings)

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "GET":
        return show(day=request.args.get("date", ""))
    f = request.form
    try:
        day = date.fromisoformat(f["date"]).isoformat()
    except ValueError:
        return show("Please choose a valid date.")
    slot = f"{day} {f.get('time', '')}"
    # check again on the server, because the browser can be tricked
    if f.get("time") not in TIMES or slot <= now():
        return show("Please choose a future time.", day)
    phone = f["phone"]
    if f["service"] not in SERVICES or len(phone) != 10 or not phone.isdigit():
        return show("Please check your service and phone number.", day)
    db = get_db()
    try:
        with db:
            db.execute("INSERT INTO appointment VALUES (?, ?, ?, ?)",
                       (f["name"], slot, f["service"], phone))
        message = "Booked!"
    except sqlite3.IntegrityError:
        message = "That time is already taken."
    db.close()
    return show(message, day)

@app.route("/login", methods=["POST"])
def login():
    typed = request.form["password"]
    if ADMIN_PASSWORD and secrets.compare_digest(typed.encode(), ADMIN_PASSWORD.encode()):
        session["admin"] = True
        return redirect("/")
    return show("Wrong password.")

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/")

@app.route("/cancel/<int:booking_id>", methods=["POST"])
def cancel(booking_id):
    if not session.get("admin"):
        abort(403)  # not allowed
    db = get_db()
    with db:
        db.execute("DELETE FROM appointment WHERE rowid = ?", (booking_id,))
    db.close()
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)