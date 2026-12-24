import sqlite3
from flask import Flask, request, render_template_string, redirect

app = Flask(__name__)

PAGE = """
<h1>Book an appointment</h1>
<p>{{ message }}</p>
<form method="post">
  <input name="name" placeholder="Your name" required>
  <input name="slot" type="datetime-local" required>
  <button>Book</button>
</form>
<ul>{% for id, name, slot in bookings %}
  <li>{{ slot }} - {{ name }}
    <form method="post" action="/cancel/{{ id }}"><button>Cancel</button></form>
  </li>
{% endfor %}</ul>
"""

@app.route("/", methods=["GET", "POST"])
def home():
    db = sqlite3.connect("booking.db")
    # UNIQUE stops two people from booking the same time
    db.execute("CREATE TABLE IF NOT EXISTS booking (name TEXT, slot TEXT UNIQUE)")
    message = ""
    if request.method == "POST":
        try:
            with db:  # saves the change
                db.execute("INSERT INTO booking VALUES (?, ?)",
                           (request.form["name"], request.form["slot"]))
            message = "Booked!"
        except sqlite3.IntegrityError:
            message = "That time is already taken."
    bookings = db.execute("SELECT rowid, name, slot FROM booking ORDER BY slot").fetchall()
    db.close()
    return render_template_string(PAGE, message=message, bookings=bookings)

@app.route("/cancel/<int:booking_id>", methods=["POST"])
def cancel(booking_id):
    db = sqlite3.connect("booking.db")
    with db:
        db.execute("DELETE FROM booking WHERE rowid = ?", (booking_id,))
    db.close()
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)