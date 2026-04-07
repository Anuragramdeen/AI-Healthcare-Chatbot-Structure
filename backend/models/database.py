"""SQLite database helpers and schema initialization."""

from pathlib import Path
import sqlite3

from flask import current_app


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_profiles (
    user_id INTEGER PRIMARY KEY,
    username TEXT UNIQUE,
    phone TEXT DEFAULT '',
    date_of_birth TEXT DEFAULT '',
    address TEXT DEFAULT '',
    blood_group TEXT DEFAULT '',
    allergies TEXT DEFAULT '',
    current_medications TEXT DEFAULT '',
    emergency_contact TEXT DEFAULT '',
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    symptoms TEXT NOT NULL,
    result TEXT NOT NULL,
    date TEXT NOT NULL,
    entry_type TEXT NOT NULL DEFAULT 'symptom',
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS prescriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    medicine_name TEXT NOT NULL,
    details TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_history_user_id ON history (user_id, date DESC);
CREATE INDEX IF NOT EXISTS idx_prescriptions_user_id ON prescriptions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_prescriptions_batch_id ON prescriptions (batch_id);
"""


def _resolve_database_path(database_path=None) -> Path:
    if database_path is not None:
        return Path(database_path)
    return Path(current_app.config["DATABASE_PATH"])


def get_connection(database_path=None) -> sqlite3.Connection:
    """Return a SQLite connection with dictionary-like rows enabled."""
    path = _resolve_database_path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_database(database_path=None) -> None:
    """Create the database file and required tables if they do not exist."""
    connection = get_connection(database_path)
    try:
        connection.executescript(SCHEMA)
        connection.commit()
    finally:
        connection.close()
