import hashlib
import json
import sqlite3
from datetime import datetime

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import Config


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="auth-token")


def sign_token(user_id: int, username: str) -> str:
    return _get_serializer().dumps({"id": user_id, "username": username})


def verify_token(token: str, max_age: int = 60 * 60 * 24 * 7):
    if not token:
        return None
    try:
        return _get_serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


def init_databases():
    """Initialize users and trips SQLite tables and safely migrate legacy columns."""
    with sqlite3.connect(Config.USERS_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
            """
        )
        conn.commit()

    with sqlite3.connect(Config.TRIPS_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                origin TEXT,
                destination TEXT,
                start_date TEXT,
                days INTEGER,
                travelers INTEGER,
                budget REAL,
                currency TEXT,
                travel_style TEXT,
                interest TEXT,
                plan_json TEXT,
                created_at TEXT
            )
            """
        )
        existing_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(trips)").fetchall()
        }
        migrations = [
            ("username", "TEXT"),
            ("origin", "TEXT"),
            ("start_date", "TEXT"),
            ("days", "INTEGER"),
            ("travelers", "INTEGER"),
            ("budget", "REAL"),
            ("currency", "TEXT"),
            ("travel_style", "TEXT"),
            ("interest", "TEXT"),
            ("plan_json", "TEXT"),
            ("created_at", "TEXT"),
        ]
        for col, col_type in migrations:
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE trips ADD COLUMN {col} {col_type}")
        conn.commit()


def _verify_password(stored_hash: str, password: str) -> bool:
    """Verify both Werkzeug hashes and legacy SHA-256 hex digests."""
    if not stored_hash:
        return False
    if stored_hash.startswith(("pbkdf2:", "scrypt:")):
        return check_password_hash(stored_hash, password)
    legacy_sha256 = hashlib.sha256(password.encode()).hexdigest()
    return stored_hash == legacy_sha256


def register_user(username: str, password: str):
    init_databases()
    clean_username = username.strip()
    hashed = generate_password_hash(password)
    try:
        with sqlite3.connect(Config.USERS_DB_PATH) as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (clean_username, hashed),
            )
            conn.commit()
            return {"id": cursor.lastrowid, "username": clean_username}
    except sqlite3.IntegrityError:
        return None


def authenticate_user(username: str, password: str):
    init_databases()
    clean_username = username.strip()
    with sqlite3.connect(Config.USERS_DB_PATH) as conn:
        row = conn.execute(
            "SELECT id, username, password FROM users WHERE username = ?",
            (clean_username,),
        ).fetchone()
    if row and _verify_password(row[2], password):
        return {"id": row[0], "username": row[1]}
    return None


def save_trip(username: str, payload: dict) -> int:
    init_databases()
    interests = payload.get("interests", [])
    interest_str = (
        ", ".join(interests) if isinstance(interests, list) else str(interests or "")
    )
    plan_data = payload.get("plan")
    plan_json = json.dumps(plan_data) if plan_data is not None else None
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with sqlite3.connect(Config.TRIPS_DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO trips (
                username, origin, destination, start_date,
                days, travelers, budget, currency, travel_style,
                interest, plan_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                str(payload.get("origin", "")).strip(),
                str(payload.get("destination", "")).strip(),
                str(payload.get("start_date", "")).strip(),
                int(payload.get("days", 3)),
                int(payload.get("travelers", 2)),
                float(payload.get("budget", 50000)),
                str(payload.get("currency", "INR")).strip(),
                str(payload.get("travel_style", "Balanced")).strip(),
                interest_str,
                plan_json,
                created_at,
            ),
        )
        conn.commit()
        return cursor.lastrowid


def get_user_trips(username: str) -> list:
    init_databases()
    with sqlite3.connect(Config.TRIPS_DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, username, origin, destination, start_date,
                   days, travelers, budget, currency, travel_style,
                   interest, plan_json, created_at
            FROM trips
            WHERE username = ?
            ORDER BY id DESC
            """,
            (username,),
        ).fetchall()

    trips = []
    for row in rows:
        plan = None
        if row["plan_json"]:
            try:
                plan = json.loads(row["plan_json"])
            except json.JSONDecodeError:
                plan = None
        trips.append(
            {
                "id": row["id"],
                "origin": row["origin"] or "",
                "destination": row["destination"] or "",
                "start_date": row["start_date"] or "",
                "days": row["days"] or 3,
                "travelers": row["travelers"] or 1,
                "budget": row["budget"] or 0,
                "currency": row["currency"] or "INR",
                "travel_style": row["travel_style"] or "Balanced",
                "interest": row["interest"] or "",
                "plan": plan,
                "created_at": row["created_at"] or "",
            }
        )
    return trips


def delete_trip(username: str, trip_id: int) -> bool:
    init_databases()
    with sqlite3.connect(Config.TRIPS_DB_PATH) as conn:
        cursor = conn.execute(
            "DELETE FROM trips WHERE id = ? AND username = ?",
            (trip_id, username),
        )
        conn.commit()
        return cursor.rowcount > 0
