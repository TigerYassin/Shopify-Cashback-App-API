import json
import sqlite3
from typing import Any

DATABASE = "chat.db"


def get_connection():
    conn = sqlite3.connect(DATABASE)
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS store (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def get_value(key: str) -> Any:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM store WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    if row is None:
        return None
    return json.loads(row[0])


def set_value(key: str, value: Any):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO store (key, value) VALUES (?, ?)",
        (key, json.dumps(value)),
    )
    conn.commit()
    conn.close()


def delete_value(key: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM store WHERE key = ?", (key,))
    conn.commit()
    conn.close()


def key_exists(key: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM store WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row is not None


init_db()
