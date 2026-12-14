import os
from pathlib import Path
import sqlite3

from werkzeug.security import generate_password_hash


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "spendly.db"


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("SPENDLY_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_db(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Return a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(str(resolve_db_path(db_path)))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str | Path | None = None) -> None:
    """Create all tables if they do not already exist."""
    conn = get_db(db_path)
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    amount REAL NOT NULL CHECK (amount > 0),
                    category TEXT NOT NULL,
                    expense_date TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
                """
            )
    finally:
        conn.close()


def seed_db(db_path: str | Path | None = None) -> None:
    """Insert sample development data if the database is empty."""
    init_db(db_path)
    conn = get_db(db_path)
    try:
        with conn:
            existing = conn.execute("SELECT id FROM users LIMIT 1").fetchone()
            if existing:
                return
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (
                    "Demo User",
                    "demo@spendly.local",
                    generate_password_hash("demo1234"),
                ),
            )
            user_id = cursor.lastrowid
            sample_expenses = [
                (user_id, "Groceries", 1250.0, "Food", "2026-04-01", "Weekly market"),
                (user_id, "Metro Pass", 600.0, "Transport", "2026-04-03", "Monthly pass"),
                (user_id, "Internet Bill", 999.0, "Utilities", "2026-04-05", "Fiber plan"),
            ]
            conn.executemany(
                "INSERT INTO expenses (user_id, title, amount, category, expense_date, notes) VALUES (?, ?, ?, ?, ?, ?)",
                sample_expenses,
            )
    finally:
        conn.close()
