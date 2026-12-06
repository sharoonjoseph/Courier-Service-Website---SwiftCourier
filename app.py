import os
import sqlite3
import secrets
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, session, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
DATABASE = os.path.join(app.root_path, "courier.db")

STATUSES = [
    "Booking Confirmed", "Picked Up", "In Transit",
    "Out for Delivery", "Delivered", "Delivery Exception"
]

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'customer',
        created_at TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS shipments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tracking_number TEXT UNIQUE NOT NULL,
        user_id INTEGER NOT NULL,
        sender_name TEXT NOT NULL,
        receiver_name TEXT NOT NULL,
        sender_phone TEXT NOT NULL,
        receiver_phone TEXT NOT NULL,
        pickup_address TEXT NOT NULL,
        delivery_address TEXT NOT NULL,
        service_type TEXT NOT NULL,
        package_description TEXT NOT NULL,
        weight REAL NOT NULL,
        price REAL NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS tracking_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shipment_id INTEGER NOT NULL,
        status TEXT NOT NULL,
        note TEXT NOT NULL,
        location TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(shipment_id) REFERENCES shipments(id)
    )""")
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@swiftcourier.local").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin123!")
    exists = db.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
    if not exists:
        db.execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                    ("SwiftCourier Admin", admin_email,generate_password_hash(admin_password, method="pbkdf2:sha256"),"admin", datetime.now().strftime("%Y-%m-%d %H:%M")))
    db.commit()
    db.close()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id") or session.get("role") != "admin":
            flash("Administrator access required.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {"current_user": session.get("name"), "user_role": session.get("role")}

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter all details. Password must be at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            db = get_db()
            db.execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                       (name, email, generate_password_hash(password, method="pbkdf2:sha256"),
                        "customer", datetime.now().strftime("%Y-%m-%d %H:%M")))
            db.commit()
            flash("Account created. Please sign in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("admin") if user["role"] == "admin" else url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    shipments = db.execute("SELECT * FROM shipments WHERE user_id=? ORDER BY id DESC",
                           (session["user_id"],)).fetchall()
    total = len(shipments)
    delivered = sum(s["status"] == "Delivered" for s in shipments)
    active = total - delivered
    return render_template("dashboard.html", shipments=shipments,
                           total=total, delivered=delivered, active=active)

@app.route("/book", methods=["GET", "POST"])
@login_required
def book():
    if request.method == "POST":
        fields = ["sender_name", "receiver_name", "sender_phone", "receiver_phone",
                  "pickup_address", "delivery_address", "service_type",
                  "package_description", "weight"]
        data = {key: request.form.get(key, "").strip() for key in fields}
        try:
            weight = float(data["weight"])
            if weight <= 0 or any(not data[k] for k in fields):
                raise ValueError
        except ValueError:
            flash("Please complete every field and enter a valid package weight.", "danger")
            return render_template("book.html")
        rates = {"Standard": 120, "Express": 250, "International": 850}
        price = rates.get(data["service_type"], 120) + max(0, weight - 1) * 35
        tracking = "SC" + secrets.token_hex(4).upper()
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        db = get_db()
        cur = db.execute("""INSERT INTO shipments
            (tracking_number,user_id,sender_name,receiver_name,sender_phone,receiver_phone,
             pickup_address,delivery_address,service_type,package_description,weight,price,
             status,created_at,updated_at)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
             (tracking, session["user_id"], data["sender_name"], data["receiver_name"],
              data["sender_phone"], data["receiver_phone"], data["pickup_address"],
              data["delivery_address"], data["service_type"], data["package_description"],
              weight, price, "Booking Confirmed", now, now))
        shipment_id = cur.lastrowid
        db.execute("""INSERT INTO tracking_events(shipment_id,status,note,location,created_at)
                      VALUES(?,?,?,?,?)""",
                   (shipment_id, "Booking Confirmed", "Shipment booking created.", "Booking Portal", now))
        db.commit()
        flash(f"Shipment booked! Tracking number: {tracking}", "success")
        return redirect(url_for("track", tracking_number=tracking))
    return render_template("book.html")

@app.route("/track", methods=["GET", "POST"])
def track():
    tracking_number = request.values.get("tracking_number", "").strip().upper()
    shipment = None
    events = []
    if tracking_number:
        db = get_db()
        shipment = db.execute("SELECT * FROM shipments WHERE tracking_number=?",
                              (tracking_number,)).fetchone()
        if shipment:
            events = db.execute("SELECT * FROM tracking_events WHERE shipment_id=? ORDER BY id DESC",
                                (shipment["id"],)).fetchall()
        else:
            flash("No shipment found with that tracking number.", "warning")
    return render_template("track.html", shipment=shipment, events=events,
                           tracking_number=tracking_number)

@app.route("/admin")
@admin_required
def admin():
    db = get_db()
    shipments = db.execute("""SELECT s.*, u.name AS customer_name FROM shipments s
                              JOIN users u ON s.user_id=u.id ORDER BY s.id DESC""").fetchall()
    total = len(shipments)
    delivered = sum(s["status"] == "Delivered" for s in shipments)
    revenue = sum(s["price"] for s in shipments)
    return render_template("admin.html", shipments=shipments, statuses=STATUSES,
                           total=total, delivered=delivered, revenue=revenue)

@app.route("/admin/update/<int:shipment_id>", methods=["POST"])
@admin_required
def update_status(shipment_id):
    status = request.form.get("status", "")
    note = request.form.get("note", "").strip() or "Shipment status updated."
    location = request.form.get("location", "").strip() or "Courier Network"
    if status not in STATUSES:
        flash("Invalid shipment status.", "danger")
        return redirect(url_for("admin"))
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    db = get_db()
    shipment = db.execute("SELECT id FROM shipments WHERE id=?", (shipment_id,)).fetchone()
    if not shipment:
        flash("Shipment not found.", "danger")
        return redirect(url_for("admin"))
    db.execute("UPDATE shipments SET status=?,updated_at=? WHERE id=?",
               (status, now, shipment_id))
    db.execute("""INSERT INTO tracking_events(shipment_id,status,note,location,created_at)
                  VALUES(?,?,?,?,?)""", (shipment_id, status, note, location, now))
    db.commit()
    flash("Shipment status updated.", "success")
    return redirect(url_for("admin"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
