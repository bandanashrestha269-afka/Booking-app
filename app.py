import sqlite3
from flask import Flask, request, render_template_string

app = Flask(__name__)

PAGE = """
<h1>Book an appointment</h1>
<p>{{ message }}</p>
<form method="post">
  <input name="name" placeholder="Your name" required>
  <input name="slot" type="datetime-local" required>
  <button>Book</button>
</form>
<ul>{% for name, slot in bookings %}<li>{{ slot }} - {{ name }}</li>{% endfor %}</ul>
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
    bookings = db.execute("SELECT name, slot FROM booking ORDER BY slot").fetchall()
    db.close()
    return render_template_string(PAGE, message=message, bookings=bookings)

if __name__ == "__main__":
    app.run(debug=True)