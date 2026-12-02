import os
from dotenv import load_dotenv

load_dotenv(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        ".env"
    )
)
import requests
import os
import sys
import sqlite3
import secrets
import hmac
import getpass
import re
import json
import joblib
import numpy as np
import pandas as pd
import smtplib
import ssl
import hashlib
import time
import firebase_admin
from firebase_admin import credentials
from firebase_admin import auth as firebase_auth
from email.message import EmailMessage
from functools import wraps
from datetime import timedelta

from flask import (
    Flask,
    jsonify,
    request,
    send_from_directory,
    session,
    redirect
)

from flask_cors import CORS

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# ==========================================
# 1. PROJECT PATHS
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ==========================================
# FIREBASE INITIALIZATION
# ==========================================

FIREBASE_KEY_PATH = os.environ.get(
    "GOOGLE_APPLICATION_CREDENTIALS",
    os.path.join(
        BASE_DIR,
        "firebase-service-account.json"
    )
)

if not firebase_admin._apps:

    cred = credentials.Certificate(FIREBASE_KEY_PATH)

    firebase_admin.initialize_app(
        cred,
        {"projectId": "ckd-ai-c4908"}
    )

print("Firebase initialized successfully")
FIREBASE_API_KEY = os.environ.get("FIREBASE_API_KEY")
PROJECT_DIR = os.path.dirname(BASE_DIR)

FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")
LOGO_PATH = os.path.join(
    FRONTEND_DIR,
    "images",
    "ckd-logo.png"
)

print("Logo path:", LOGO_PATH)
print("Logo exists:", os.path.isfile(LOGO_PATH))

if os.path.isfile(LOGO_PATH):
    print("Logo size:", os.path.getsize(LOGO_PATH), "bytes")
MODEL_PATH = os.path.join(
    BASE_DIR,
    "models",
    "ckd_model.joblib"
)
print("Frontend folder:", FRONTEND_DIR)
print("Admin file exists:", os.path.exists(
    os.path.join(FRONTEND_DIR, "admin.html")
))
DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "users.db")
)

SECRET_KEY_PATH = os.path.join(
    BASE_DIR,
    ".flask_secret_key"
)


# ==========================================
# 2. FLASK APPLICATION
# ==========================================

app = Flask(
    __name__,
    static_folder=FRONTEND_DIR,
    static_url_path=""
)


def get_secret_key():
    """
    Use an environment secret key if provided.
    Otherwise, create a persistent local key file.
    """

    environment_key = os.environ.get("FLASK_SECRET_KEY")

    if environment_key:
        return environment_key

    if os.path.exists(SECRET_KEY_PATH):
        with open(SECRET_KEY_PATH, "r") as file:
            return file.read().strip()

    key = secrets.token_hex(32)

    with open(SECRET_KEY_PATH, "w") as file:
        file.write(key)

    return key


app.secret_key = os.environ["SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.environ.get("RENDER") == "true"
    )
)


# Same-origin frontend requests do not require CORS.
# Keep this only if your frontend is served from another origin.
CORS(app)


# ==========================================
# 3. DATABASE CONNECTION
# ==========================================
def send_reset_email(recipient_email, reset_link):

    sender_email = os.environ["SMTP_EMAIL"]
    sender_password = os.environ["SMTP_PASSWORD"]

    message = EmailMessage()

    message["Subject"] = "Reset your password for CKD AI"
    message["From"] = f"CKD AI <{sender_email}>"
    message["To"] = recipient_email

    message.set_content(f"""
Hello,

We received a request to reset your CKD AI password.

Click the following link to reset your password:

{reset_link}

This link expires in 15 minutes.

If you did not request a password reset,
please ignore this email.

Thanks,
CKD AI Team
Chronic Kidney Disease AI Screening System
""")

    with smtplib.SMTP(
        "smtp.gmail.com",
        587,
        timeout=30
    ) as server:

        server.ehlo()

        server.starttls(
            context=ssl.create_default_context()
        )

        server.ehlo()

        server.login(sender_email, sender_password)

        server.send_message(message)

    print("Password reset email sent successfully!")


def get_db():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_auth_db():

    with get_db() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                email TEXT NOT NULL UNIQUE COLLATE NOCASE,

                password_hash TEXT NOT NULL,

                role TEXT NOT NULL DEFAULT 'patient',

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


init_auth_db()
# ==========================================
# FIREBASE USER DATABASE MIGRATION
# ==========================================

def init_firebase_db():

    with get_db() as db:

        columns = [
            row["name"]
            for row in db.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        ]

        if "firebase_uid" not in columns:

            db.execute("""
                ALTER TABLE users
                ADD COLUMN firebase_uid TEXT
            """)

        db.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_users_firebase_uid
            ON users(firebase_uid)
        """)


init_firebase_db()
# ==========================================
# PASSWORD RESET DATABASE
# ==========================================

def init_password_reset_db():

    with get_db() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS password_resets (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id INTEGER NOT NULL,

                token_hash TEXT NOT NULL UNIQUE,

                expires_at INTEGER NOT NULL,

                used INTEGER NOT NULL DEFAULT 0,

                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)


init_password_reset_db()

# ==========================================
# SCREENING HISTORY DATABASE
# ==========================================

def init_screenings_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS screenings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                prediction TEXT NOT NULL,
                risk_probability REAL,
                patient_inputs TEXT,
                explanation TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

init_screenings_db()
def init_doctor_access_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS doctor_patient_access (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doctor_id INTEGER NOT NULL,
                patient_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(doctor_id, patient_id),
                FOREIGN KEY (doctor_id) REFERENCES users(id),
                FOREIGN KEY (patient_id) REFERENCES users(id)
            )
        """)

init_doctor_access_db()


# ==========================================
# 4. CSRF SECURITY
# ==========================================

PUBLIC_PATHS = {
    "/",
    "/login.html",
    "/register.html",
    "/doctor-login.html",
    "/login",
    "/register",
    "/csrf-token",
    "/health",
    "/model-info",
    "/forgot-password.html"
    "/manifest.json",
    "/service-worker.js",
}


@app.route("/csrf-token", methods=["GET"])
def csrf_token():

    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    return jsonify({
        "csrf_token": session["csrf_token"]
    })


@app.before_request
def protect_pages():
    # Allow public PWA files
    if request.path in {
        "/manifest.json",
        "/service-worker.js"
    }:
        return None
    # All POST requests must contain a valid CSRF token.
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:

        token = request.headers.get("X-CSRF-Token", "")
        expected = session.get("csrf_token", "")

        if not expected or not hmac.compare_digest(
            token,
            expected
        ):

            return jsonify({
                "status": "error",
                "message": (
                    "Invalid security token. "
                    "Refresh the page and try again."
                )
            }), 403

        # Public pages and APIs
    if request.path in PUBLIC_PATHS or request.path in {
        "/forgot-password.html",
        "/reset-password.html",
        "/forgot-password",
        "/reset-password"
    }:
        return None

    # Allow frontend static assets
    if request.path.startswith((
        "/css/",
        "/js/",
        "/images/",
        "/assets/"
    )):
        return None

    if request.path == "/favicon.ico":
        return None

    # All other pages and APIs require login
    if not session.get("user_id"):

        if request.path.startswith(("/admin/", "/patient/")):
             return jsonify({
        "status": "error",
        "message": "Please log in first."
    }), 401

        if request.path == "/predict":
            return jsonify({
                "status": "error",
                "message": "Please log in first."
            }), 401

        return redirect("/login.html")

    # Admin page requires admin role
    if request.path == "/admin.html":

        if session.get("role") != "admin":
            return redirect("/screening.html")

    return None


# ==========================================
# 5. AUTHENTICATION DECORATORS
# ==========================================

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):

            return jsonify({
                "status": "error",
                "message": "Please log in first."
            }), 401

        return function(*args, **kwargs)

    return wrapper


def admin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):

            return jsonify({
                "status": "error",
                "message": "Please log in first."
            }), 401

        if session.get("role") != "admin":

            return jsonify({
                "status": "error",
                "message": "Admin access required."
            }), 403

        return function(*args, **kwargs)

    return wrapper

def screening_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):
            return jsonify({
                "status": "error",
                "message": "Please log in first."
            }), 401

        if session.get("role") not in ("patient", "doctor"):
            return jsonify({
                "status": "error",
                "message": "Screening access denied."
            }), 403

        return function(*args, **kwargs)

    return wrapper
def patient_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"status": "error", "message": "Please log in first."}), 401
        if session.get("role") != "patient":
            return jsonify({"status": "error", "message": "Patient access required."}), 403
        return function(*args, **kwargs)
    return wrapper
def doctor_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({
                "status": "error",
                "message": "Please log in first."
            }), 401

        if session.get("role") != "doctor":
            return jsonify({
                "status": "error",
                "message": "Doctor access required."
            }), 403

        return function(*args, **kwargs)

    return wrapper

def create_firebase_account(name, email, password, role):

    firebase_user = None

    try:

        with get_db() as db:

            db.execute("BEGIN IMMEDIATE")

            existing = db.execute("""
                SELECT id FROM users
                WHERE email = ?
            """, (email,)).fetchone()

            if existing:
                raise ValueError("Email already registered.")

            firebase_user = firebase_auth.create_user(
                email=email,
                password=password,
                display_name=name
            )

            db.execute("""
                INSERT INTO users (
                    name,
                    email,
                    password_hash,
                    role,
                    firebase_uid
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                name,
                email,
                "!firebase-managed",
                role,
                firebase_user.uid
            ))

        return firebase_user.uid

    except Exception:

        if firebase_user is not None:

            try:
                firebase_auth.delete_user(firebase_user.uid)

            except Exception:
                app.logger.exception(
                    "Firebase account cleanup failed"
                )

        raise
# ==========================================
# 6. USER REGISTRATION API
# ==========================================

@app.route("/register", methods=["POST"])
def register():

    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not isinstance(password, str):

        return jsonify({
            "status": "error",
            "message": "Invalid password."
        }), 400

    if not name or not email or not password:

        return jsonify({
            "status": "error",
            "message": "All fields are required."
        }), 400

    if len(name) > 100 or len(email) > 254:

        return jsonify({
            "status": "error",
            "message": "Name or email is too long."
        }), 400

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", email
    ):

        return jsonify({
            "status": "error",
            "message": "Enter a valid email address."
        }), 400

    if not 8 <= len(password) <= 128:

        return jsonify({
            "status": "error",
            "message": "Password must be 8 to 128 characters."
        }), 400

    try:

        create_firebase_account(
            name,
            email,
            password,
            "patient"
        )

        return jsonify({
            "status": "success",
            "message": "Registration successful. Please log in."
        }), 201

    except (
        ValueError,
        sqlite3.IntegrityError,
        firebase_auth.EmailAlreadyExistsError
    ):

        return jsonify({
            "status": "error",
            "message": "This email is already registered or invalid."
        }), 409

    except Exception:

        app.logger.exception("Registration failed")

        return jsonify({
            "status": "error",
            "message": "Registration could not be completed."
        }), 500
def verify_firebase_password(user, password):

    if not FIREBASE_API_KEY:
        return False

    if not user["firebase_uid"]:
        return False

    url = (
        "https://identitytoolkit.googleapis.com/v1/"
        "accounts:signInWithPassword"
    )

    try:

        response = requests.post(
            url,
            params={"key": FIREBASE_API_KEY},
            json={
                "email": user["email"],
                "password": password,
                "returnSecureToken": True
            },
            timeout=15
        )

        if response.status_code != 200:
            return False

        token = response.json()["idToken"]

        decoded = firebase_auth.verify_id_token(
            token,
            check_revoked=True
        )

        return decoded["uid"] == user["firebase_uid"]

    except Exception:

        app.logger.exception(
            "Firebase authentication failed"
        )

        return False
def migrate_existing_user(user, password):

    if user["firebase_uid"]:
        return False

    if not check_password_hash(
        user["password_hash"],
        password
    ):
        return False

    firebase_user = None

    try:

        with get_db() as db:

            db.execute("BEGIN IMMEDIATE")

            current = db.execute("""
                SELECT * FROM users
                WHERE id = ?
            """, (user["id"],)).fetchone()

            if not current or current["firebase_uid"]:
                return False

            if not check_password_hash(
                current["password_hash"],
                password
            ):
                return False

            firebase_user = firebase_auth.create_user(
                email=current["email"],
                password=password,
                display_name=current["name"]
            )

            db.execute("""
                UPDATE users
                SET firebase_uid = ?,
                    password_hash = ?
                WHERE id = ?
            """, (
                firebase_user.uid,
                "!firebase-managed",
                current["id"]
            ))

        return True

    except Exception:

        if firebase_user is not None:

            try:
                firebase_auth.delete_user(firebase_user.uid)

            except Exception:
                app.logger.exception(
                    "Firebase migration cleanup failed"
                )

        app.logger.exception("Firebase migration failed")

        return False
# ==========================================
# 7. USER LOGIN API
# ==========================================

@app.route("/login", methods=["POST"])
def login():

    data = request.get_json(silent=True) or {}

    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    portal = str(data.get("portal", "")).strip().lower()

    if not isinstance(password, str) or not password:

        return jsonify({
            "status": "error",
            "message": "Invalid email or password."
        }), 400

    with get_db() as db:

        user = db.execute("""
            SELECT * FROM users
            WHERE email = ?
        """, (email,)).fetchone()

    if not user:

        return jsonify({
            "status": "error",
            "message": "Invalid email or password."
        }), 401

    if portal == "doctor" and user["role"] != "doctor":

        return jsonify({
            "status": "error",
            "message": "This is not a doctor account."
        }), 403

    if portal == "patient" and user["role"] not in (
        "patient", "admin"
    ):

        return jsonify({
            "status": "error",
            "message": "Please use the doctor login page."
        }), 403

    # Firebase authentication

    if user["firebase_uid"]:

        authenticated = verify_firebase_password(
            user,
            password
        )

    else:

        authenticated = migrate_existing_user(
            user,
            password
        )

    if not authenticated:

        return jsonify({
            "status": "error",
            "message": "Login failed. Check your credentials or contact support."
        }), 401

    # Create authenticated Flask session

    session.clear()
    session.permanent = True

    session["user_id"] = user["id"]
    session["name"] = user["name"]
    session["email"] = user["email"]
    session["role"] = user["role"]

    session["csrf_token"] = secrets.token_hex(32)

    if user["role"] == "admin":

        redirect_url = "/admin.html"

    elif user["role"] == "doctor":

        redirect_url = "/doctor-dashboard.html"

    else:

        redirect_url = "/patient-dashboard.html"

    return jsonify({
        "status": "success",
        "message": "Login successful.",
        "name": user["name"],
        "role": user["role"],
        "redirect": redirect_url
    })

    return jsonify({
        "status": "error",
        "message": "Invalid email or password."
    }), 401
@app.route("/doctor/register", methods=["POST"])
@admin_required
def doctor_register():

    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not isinstance(password, str):
        return jsonify({
            "status": "error",
            "message": "Invalid password."
        }), 400

    if not name or not email or not password:
        return jsonify({
            "status": "error",
            "message": "All fields are required."
        }), 400

    if len(name) > 100 or len(email) > 254:
        return jsonify({
            "status": "error",
            "message": "Name or email is too long."
        }), 400

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({
            "status": "error",
            "message": "Enter a valid email address."
        }), 400

    if len(password) < 8 or len(password) > 128:
        return jsonify({
            "status": "error",
            "message": "Password must be 8 to 128 characters."
        }), 400

    try:
        create_firebase_account(
            name,
            email,
            password,
            "doctor"
        )

        return jsonify({
            "status": "success",
            "message": "Doctor registration successful. Please log in."
        }), 201

    except (
        ValueError,
        sqlite3.IntegrityError,
        firebase_auth.EmailAlreadyExistsError
    ):
        return jsonify({
            "status": "error",
            "message": "This email is already registered or invalid."
        }), 409

    except Exception:
        app.logger.exception("Doctor registration error")

        return jsonify({
            "status": "error",
            "message": "Registration could not be completed."
        }), 500


# ==========================================
# 8. LOGOUT API
# ==========================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    session.clear()

    return jsonify({
        "status": "success",
        "message": "Logged out successfully.",
        "redirect": "/login.html"
    })


# ==========================================
# 9. CURRENT USER API
# ==========================================

@app.route("/me", methods=["GET"])
def current_user():

    if not session.get("user_id"):

        return jsonify({
            "logged_in": False
        })

    return jsonify({
        "logged_in": True,
        "user_id": session["user_id"],
        "name": session["name"],
        "email": session["email"],
        "role": session["role"]
    })


# ==========================================
# 10. ADMIN DASHBOARD API
# ==========================================

@app.route("/admin/dashboard", methods=["GET"])
@admin_required
def admin_dashboard():

    with get_db() as db:
        total_users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_patients = db.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'patient'"
        ).fetchone()[0]
        total_admins = db.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin'"
        ).fetchone()[0]
        total_screenings = db.execute(
            "SELECT COUNT(*) FROM screenings"
        ).fetchone()[0]
        ckd_predictions = db.execute(
            "SELECT COUNT(*) FROM screenings WHERE prediction = 'CKD'"
        ).fetchone()[0]
        not_ckd_predictions = db.execute(
            "SELECT COUNT(*) FROM screenings WHERE prediction = 'NOT CKD'"
        ).fetchone()[0]
        activity_rows = db.execute("""
            SELECT date(created_at, 'localtime') AS day, COUNT(*) AS total
            FROM screenings
            WHERE date(created_at, 'localtime') >= date('now', 'localtime', '-6 days')
            GROUP BY date(created_at)
            ORDER BY day
        """).fetchall()

    activity = {row["day"]: row["total"] for row in activity_rows}
    from datetime import date, timedelta as date_timedelta
    activity_labels = []
    for offset in range(6, -1, -1):
        day = date.today() - date_timedelta(days=offset)
        activity_labels.append({
            "date": day.isoformat(),
            "label": day.strftime("%a"),
            "total": activity.get(day.isoformat(), 0)
        })

    return jsonify({
        "status": "success",
        "total_users": total_users,
        "total_patients": total_patients,
        "total_admins": total_admins,
        "total_screenings": total_screenings,
        "ckd_predictions": ckd_predictions,
        "not_ckd_predictions": not_ckd_predictions,
        "activity": activity_labels
    })


# ==========================================
# 11. ADMIN USER LIST API
# ==========================================

@app.route("/admin/users", methods=["GET"])
@admin_required
def admin_users():

    with get_db() as db:

        users = db.execute("""
            SELECT id, name, email, role, created_at
            FROM users
            ORDER BY id DESC
        """).fetchall()

    return jsonify({
        "status": "success",
        "users": [dict(user) for user in users]
    })
# ==========================================
# PATIENT DASHBOARD API
# ==========================================

@app.route("/patient/dashboard", methods=["GET"])
@login_required
def patient_dashboard():

    if session.get("role") != "patient":
        return jsonify({
            "status": "error",
            "message": "Patient access required."
        }), 403

    try:
        with get_db() as db:

            user = db.execute("""
                SELECT name FROM users
                WHERE id = ?
            """, (session["user_id"],)).fetchone()

            rows = db.execute("""
                SELECT id, prediction, risk_probability,
                       patient_inputs, explanation, created_at
                FROM screenings
                WHERE user_id = ?
                ORDER BY id DESC
            """, (session["user_id"],)).fetchall()

        history = []

        for row in rows:
            item = dict(row)

            item["explanation"] = json.loads(
                item["explanation"] or "{}"
            )

            item["patient_inputs"] = json.loads(
                item["patient_inputs"] or "{}"
            )

            history.append(item)

        return jsonify({
            "status": "success",
            "name": user["name"] if user else "Patient",
            "total_screenings": len(history),
            "latest": history[0] if history else None,
            "history": history
        })

    except Exception:
        app.logger.exception("Patient dashboard error")
        return jsonify({
            "status": "error",
            "message": "Could not load dashboard."
        }), 500

# ==========================================
# DOCTOR DASHBOARD APIs
# ==========================================

@app.route("/doctor/dashboard", methods=["GET"])
@doctor_required
def doctor_dashboard_api():

    doctor_id = session["user_id"]

    with get_db() as db:

        doctor = db.execute("""
            SELECT name, email
            FROM users
            WHERE id = ? AND role = 'doctor'
        """, (doctor_id,)).fetchone()

        total_patients = db.execute("""
            SELECT COUNT(*)
            FROM doctor_patient_access
            WHERE doctor_id = ? AND status = 'approved'
        """, (doctor_id,)).fetchone()[0]

        pending_requests = db.execute("""
            SELECT COUNT(*)
            FROM doctor_patient_access
            WHERE doctor_id = ? AND status = 'pending'
        """, (doctor_id,)).fetchone()[0]

        total_screenings = db.execute("""
            SELECT COUNT(*)
            FROM screenings s
            JOIN doctor_patient_access a
              ON a.patient_id = s.user_id
            WHERE a.doctor_id = ?
              AND a.status = 'approved'
        """, (doctor_id,)).fetchone()[0]

    return jsonify({
        "status": "success",
        "doctor": dict(doctor) if doctor else {},
        "total_patients": total_patients,
        "pending_requests": pending_requests,
        "total_screenings": total_screenings
    })


@app.route("/doctor/patients", methods=["GET"])
@doctor_required
def doctor_patients_api():

    doctor_id = session["user_id"]

    with get_db() as db:

        patients = db.execute("""
            SELECT
                u.id,
                u.name,
                u.email,
                a.created_at AS access_date,

                (
                    SELECT s.prediction
                    FROM screenings s
                    WHERE s.user_id = u.id
                    ORDER BY s.id DESC
                    LIMIT 1
                ) AS latest_prediction,

                (
                    SELECT s.created_at
                    FROM screenings s
                    WHERE s.user_id = u.id
                    ORDER BY s.id DESC
                    LIMIT 1
                ) AS latest_screening

            FROM doctor_patient_access a

            JOIN users u
              ON u.id = a.patient_id

            WHERE a.doctor_id = ?
              AND a.status = 'approved'

            ORDER BY u.name
        """, (doctor_id,)).fetchall()

    return jsonify({
        "status": "success",
        "patients": [dict(patient) for patient in patients]
    })


@app.route("/doctor/patients/<int:patient_id>/screenings", methods=["GET"])
@doctor_required
def doctor_patient_screenings(patient_id):

    doctor_id = session["user_id"]

    with get_db() as db:

        access = db.execute("""
            SELECT id
            FROM doctor_patient_access
            WHERE doctor_id = ?
              AND patient_id = ?
              AND status = 'approved'
        """, (doctor_id, patient_id)).fetchone()

        if not access:
            return jsonify({
                "status": "error",
                "message": "Patient has not authorized access."
            }), 403

        records = db.execute("""
            SELECT
                id,
                prediction,
                risk_probability,
                patient_inputs,
                explanation,
                created_at
            FROM screenings
            WHERE user_id = ?
            ORDER BY id DESC
        """, (patient_id,)).fetchall()

    history = []

    for record in records:
        item = dict(record)

        try:
            item["patient_inputs"] = json.loads(
                item["patient_inputs"] or "{}"
            )
            item["explanation"] = json.loads(
                item["explanation"] or "{}"
            )
        except (TypeError, ValueError):
            item["patient_inputs"] = {}
            item["explanation"] = {}

        history.append(item)

    return jsonify({
        "status": "success",
        "history": history
    })
# ==========================================
# FORGOT PASSWORD API
# ==========================================

@app.route("/forgot-password", methods=["POST"])
def forgot_password():

    data = request.get_json(silent=True) or {}

    email = str(data.get("email", "")).strip().lower()

    if not email:
        return jsonify({
            "status": "error",
            "message": "Please enter your email address."
        }), 400

    success_message = (
        "If your email is registered, "
        "a password reset link will be sent."
    )

    with get_db() as db:

        user = db.execute("""
            SELECT id, email
            FROM users
            WHERE email = ?
        """, (email,)).fetchone()

        if not user:
            return jsonify({
                "status": "success",
                "message": success_message
            })

        # Limit repeated reset requests
        recent = db.execute("""
            SELECT id FROM password_resets
            WHERE user_id = ?
            AND expires_at > ?
        """, (
            user["id"],
            int(time.time()) + 840
        )).fetchone()

        if recent:
            return jsonify({
                "status": "success",
                "message": success_message
            })

        token = secrets.token_urlsafe(32)

        token_hash = hashlib.sha256(
            token.encode()
        ).hexdigest()

        expires_at = int(time.time()) + 900

        db.execute("""
            UPDATE password_resets
            SET used = 1
            WHERE user_id = ?
        """, (user["id"],))

        db.execute("""
            INSERT INTO password_resets (
                user_id,
                token_hash,
                expires_at
            )
            VALUES (?, ?, ?)
        """, (
            user["id"],
            token_hash,
            expires_at
        ))

    base_url = os.environ.get(
        "APP_BASE_URL",
        "http://127.0.0.1:5001"
    ).rstrip("/")

    reset_link = (
        f"{base_url}/reset-password.html?token={token}"
    )

    try:

        send_reset_email(
            user["email"],
            reset_link
        )

    except Exception:

        app.logger.exception("Password reset email failed")

        with get_db() as db:
            db.execute("""
                UPDATE password_resets
                SET used = 1, expires_at = 0
                WHERE token_hash = ?
            """, (token_hash,))

    return jsonify({
        "status": "success",
        "message": success_message
    })
# ==========================================
# 12. CREATE ADMIN ACCOUNT
# ==========================================

def create_admin_account():

    print("\n===== CREATE CKD ADMIN ACCOUNT =====")

    name = input("Admin name: ").strip()
    email = input("Admin email: ").strip().lower()
    password = input("Admin password: ")

    if not name or not email:
        print("Name and email are required.")
        return

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        print("Enter a valid email address.")
        return

    if len(password) < 12 or len(password) > 128:
        print("Admin password must be 12 to 128 characters.")
        return

    try:

        with get_db() as db:

            db.execute("""
                INSERT INTO users (
                    name,
                    email,
                    password_hash,
                    role
                )
                VALUES (?, ?, ?, 'admin')
            """, (
                name,
                email,
                generate_password_hash(password)
            ))

        print("\nAdmin account created successfully!")

    except sqlite3.IntegrityError:
        print("\nThis email is already registered.")

    except sqlite3.Error:
        app.logger.exception("Admin creation database error")
        print("\nCould not create admin account.")


# ==========================================
# 13. LOAD COMPLETE CKD ML PIPELINE
# ==========================================

model = None

try:

    print("Loading CKD model...")

    if not os.path.exists(MODEL_PATH):

        raise FileNotFoundError(
            f"Model not found: {MODEL_PATH}"
        )

    model = joblib.load(MODEL_PATH)

    print("CKD model loaded successfully!")

except Exception:

    app.logger.exception("MODEL LOADING ERROR")


# ==========================================
# 14. NUMERIC FEATURES
# ==========================================

NUMERIC_FEATURES = [
    "age", "bp", "sg", "al", "su",
    "bgr", "bu", "sc", "sod", "pot", "hemo"
]

# These fields were categorical in the model's training pipeline.
CATEGORICAL_FEATURES = [
    "rbc", "pc", "pcc", "ba", "pcv", "wc", "rc",
    "htn", "dm", "cad", "appet", "pe", "ane"
]


def explain_prediction(input_df, prediction_value):
    """Return SHAP contributions grouped by original patient feature.

    The fitted preprocessing pipeline is reused, then SHAP explains the
    XGBoost estimator in its transformed feature space. Contributions are
    grouped back to the original clinical feature names.
    """
    try:
        import shap

        preprocessor = model.named_steps["preprocessor"]
        estimator = model.named_steps["model"]
        transformed = preprocessor.transform(input_df)
        feature_names = list(preprocessor.get_feature_names_out())

        explainer = shap.TreeExplainer(estimator)
        raw_values = explainer.shap_values(transformed)

        # Binary classifiers can return a list (one array per class) or an array.
        if isinstance(raw_values, list):
            values = np.asarray(raw_values[1 if len(raw_values) > 1 else 0])[0]
        else:
            values = np.asarray(raw_values)
            if values.ndim == 3:
                values = values[0, :, 1 if values.shape[-1] > 1 else 0]
            else:
                values = values[0]

        grouped = {}
        for transformed_name, contribution in zip(feature_names, values):
            # ColumnTransformer prefixes names with numeric__/categorical__.
            clean_name = transformed_name.split("__", 1)[-1]
            original_name = clean_name.split("_", 1)[0]
            grouped[original_name] = grouped.get(original_name, 0.0) + float(contribution)

        explanations = []
        for name, contribution in grouped.items():
            if name not in input_df.columns:
                continue
            supplied_value = input_df.iloc[0][name]
            if pd.isna(supplied_value):
                continue
            explanations.append({
                "feature": name,
                "value": str(supplied_value),
                "contribution": round(contribution, 6),
                "direction": "towards_ckd" if contribution > 0 else "away_from_ckd"
            })

        explanations.sort(key=lambda item: abs(item["contribution"]), reverse=True)
        return {
            "available": True,
            "method": "SHAP",
            "explained_class": "CKD" if prediction_value == 1 else "NOT CKD",
            "features": explanations[:10],
            "note": "SHAP contributions explain this model output; they are not medical causes or diagnoses."
        }
    except Exception:
        app.logger.exception("SHAP EXPLANATION ERROR")
        return {
            "available": False,
            "method": "SHAP",
            "features": [],
            "note": "The prediction was completed, but its SHAP explanation could not be calculated."
        }


# ==========================================
# 15. HOME PAGE
# ==========================================


# ==========================================
# FRONTEND PAGE ROUTES
# ==========================================

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect("/dashboard.html")
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/dashboard.html")
@login_required
def dashboard_page():

    role = session.get("role")

    if role == "admin":
        return redirect("/admin.html")

    elif role == "doctor":
        return redirect("/doctor-dashboard.html")

    else:
        return redirect("/patient-dashboard.html")

@app.route("/doctor-dashboard.html")
@doctor_required
def doctor_dashboard_page():
    return send_from_directory(
        FRONTEND_DIR,
        "doctor-dashboard.html"
    )

@app.route("/patient-dashboard.html")
@patient_required
def patient_dashboard_page():
    return send_from_directory(FRONTEND_DIR, "patient-dashboard.html")


@app.route("/login.html")
def login_page():
    return send_from_directory(FRONTEND_DIR, "login.html")


@app.route("/register.html")
def register_page():
    return send_from_directory(FRONTEND_DIR, "register.html")


@app.route("/screening.html")
@screening_required
def screening_page():
    return send_from_directory(
        FRONTEND_DIR,
        "screening.html"
    )


@app.route("/result.html")
@patient_required
def result_page():
    return send_from_directory(FRONTEND_DIR, "result.html")


@app.route("/admin.html")
@admin_required
def admin_page():
    return send_from_directory(FRONTEND_DIR, "admin.html")

# ==========================================
# 16. HEALTH CHECK
# ==========================================

@app.route("/health")
def health():

    return jsonify({
        "status": "success" if model is not None else "error",
        "message": "CKD Backend is running",
        "model_loaded": model is not None
    }), (200 if model is not None else 500)


# ==========================================
# 17. MODEL INFORMATION
# ==========================================

@app.route("/model-info")
def model_info():

    return jsonify({
        "model_name": "XGBoost CKD Pipeline",
        "model_loaded": model is not None,
        "model_file": "ckd_model.joblib",
        "features": (
            list(model.feature_names_in_)
            if model is not None
            and hasattr(model, "feature_names_in_")
            else []
        )
    })


# ==========================================
# 18. CKD PREDICTION API
# ==========================================

@app.route("/predict", methods=["POST"])
@screening_required
def predict():
    try:
        if model is None:
            return jsonify({"status": "error", "message": "CKD model is not loaded."}), 500

        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not data:
            return jsonify({"status": "error", "message": "Invalid or missing input data."}), 400

        data = {str(key).strip().lower(): value for key, value in data.items()}
                # Identify the patient for this screening
        patient_id = session["user_id"]

        if session.get("role") == "doctor":

            try:
                patient_id = int(data.get("patient_id"))
            except (TypeError, ValueError):
                return jsonify({
                    "status": "error",
                    "message": "Please select a patient."
                }), 400

            with get_db() as db:

                access = db.execute("""
                    SELECT a.id
                    FROM doctor_patient_access a
                    JOIN users u ON u.id = a.patient_id
                    WHERE a.doctor_id = ?
                    AND a.patient_id = ?
                    AND a.status = 'approved'
                    AND u.role = 'patient'
                """, (
                    session["user_id"],
                    patient_id
                )).fetchone()

            if not access:
                return jsonify({
                    "status": "error",
                    "message": "Patient has not authorized access."
                }), 403
        if not hasattr(model, "feature_names_in_"):
            return jsonify({"status": "error", "message": "Model training feature names are unavailable."}), 500

        feature_columns = list(model.feature_names_in_)
        patient = {}
        for column in feature_columns:
            value = data.get(column)
            if value is None or value == "":
                patient[column] = np.nan
            elif column in NUMERIC_FEATURES:
                patient[column] = pd.to_numeric(value, errors="coerce")
            else:
                patient[column] = str(value).strip().lower()

        input_df = pd.DataFrame([patient], columns=feature_columns)
        prediction_value = int(model.predict(input_df)[0])
        result = "CKD" if prediction_value == 1 else "NOT CKD"
        message = (
            "The model detected a CKD-associated pattern. Please consult a qualified healthcare professional."
            if prediction_value == 1 else
            "The model did not detect a CKD-associated pattern. This does not rule out kidney disease."
        )

        risk_probability = None
        if hasattr(model, "predict_proba"):
            probabilities = model.predict_proba(input_df)[0]
            classes = list(model.classes_)
            if 1 in classes:
                risk_probability = round(float(probabilities[classes.index(1)]) * 100, 2)

        explanation = explain_prediction(input_df, prediction_value)
        supplied_inputs = {
            key: (None if pd.isna(value) else str(value))
            for key, value in patient.items()
        }
        missing_features = [key for key, value in patient.items() if pd.isna(value)]

        # Persist this prediction for the currently authenticated patient.
        with get_db() as db:
            cursor = db.execute("""
                INSERT INTO screenings (
                    user_id, prediction, risk_probability,
                    patient_inputs, explanation
                )
                VALUES (?, ?, ?, ?, ?)
                        """, (
                patient_id,
                result,
                risk_probability,
                json.dumps(supplied_inputs),
                json.dumps(explanation)
            ))
            screening_id = cursor.lastrowid

        response = {
            "status": "success",
            "screening_id": screening_id,
            "result": result,
            "prediction": result,
            "prediction_value": prediction_value,
            "risk_probability": risk_probability,
            "message": message,
            "explanation": explanation,
            "patient_inputs": supplied_inputs,
            "missing_features": missing_features
        }
        return jsonify(response)

    except Exception:
        app.logger.exception("PREDICTION ERROR")
        return jsonify({"status": "error", "message": "Prediction could not be completed."}), 500

# ==========================================
# 19. RUN SERVER OR CREATE ADMIN
# ==========================================

if __name__ == "__main__":

    if "--create-admin" in sys.argv:

        create_admin_account()

    else:

        print("===================================")
        print("       CKD BACKEND SERVER")
        print("===================================")

        print("Model loaded:", model is not None)
        print("Database:", DATABASE_PATH)
        print(
           "Server:",
           os.environ.get(
               "APP_BASE_URL",
               "http://127.0.0.1:5001"
            )
        )

        print("\nREGISTERED FLASK ROUTES:")
        print(app.url_map)

        app.run(
            host="0.0.0.0",
            port=int(os.environ.get("PORT", 5001)),
            debug=False
        )
