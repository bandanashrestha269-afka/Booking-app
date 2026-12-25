import os
import secrets
import sqlite3
from flask import Flask, request, render_template_string, redirect, session, abort

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)  # signs the login cookie
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # other sites cannot use your login

# The password is NOT written in the code, because the code is public on GitHub
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

PAGE = """
<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Booking App</title>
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
  .msg { font-weight: bold; color: #047857; }
</style>
<main>
<h1>Book an appointment</h1>
<p class="msg" role="status">{{ message }}</p>
<form method="post">
  <input name="name" placeholder="Your name" required>
  <input name="slot" type="datetime-local" required>
  <button>Book</button>
</form>

{% if session.admin %}
  <h2>All bookings</h2>
  <ul>{% for id, name, slot in bookings %}
    <li><span>{{ slot.replace("T", " at ") }} - {{ name }}</span>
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
    db.execute("CREATE TABLE IF NOT EXISTS booking (name TEXT, slot TEXT UNIQUE)")
    return db

def show(message=""):
    bookings = []
    if session.get("admin"):  # only the admin gets the names
        db = get_db()
        bookings = db.execute("SELECT rowid, name, slot FROM booking ORDER BY slot").fetchall()
        db.close()
    return render_template_string(PAGE, message=message, bookings=bookings)

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "GET":
        return show()
    db = get_db()
    try:
        with db:
            db.execute("INSERT INTO booking VALUES (?, ?)",
                       (request.form["name"], request.form["slot"]))
        message = "Booked!"
    except sqlite3.IntegrityError:
        message = "That time is already taken."
    db.close()
    return show(message)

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
        db.execute("DELETE FROM booking WHERE rowid = ?", (booking_id,))
    db.close()
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)