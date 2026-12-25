# Booking App
**Live demo:** https://booking-app-k6jx.onrender.com (first load may take about a minute)

A simple appointment booking web app built with Python, Flask and SQLite.

## Features
- Book a time with your name
- Prevents two bookings for the same time
- Admin can see all bookings in time order
-  Cancel a booking
-  - Cancel a booking (admin only)
- Admin login with password
- - Choose a date and a free time slot
- Choose a service and add a phone number
- Past times cannot be booked
- Mobile-friendly design

## How to run
```
pip install flask
$env:ADMIN_PASSWORD="choose-a-password"
python app.py
```
Then open http://127.0.0.1:5000

## Next steps
- Deploy online
