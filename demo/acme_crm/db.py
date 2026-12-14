import sqlite3
import time
from datetime import date, timedelta
from pathlib import Path

from . import config, seed

VALID_STATUSES = ("pending", "approved", "rejected", "sent")

SCHEMA = """
CREATE TABLE leads (
    id TEXT PRIMARY KEY, name TEXT, company TEXT, city TEXT, email TEXT,
    product_interest TEXT, deal_value_inr INTEGER, stage TEXT, owner TEXT,
    last_contact TEXT, notes TEXT);
CREATE TABLE history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, date TEXT, kind TEXT, note TEXT);
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, title TEXT, due_date TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, subject TEXT, body TEXT,
    status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, reason TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def connect(path=config.DB_PATH):
    conn = sqlite3.connect(str(path), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def reset(path=config.DB_PATH, *, attempts=20, delay_s=0.1):
    """Rebuild the demo DB. Retries briefly: on Windows a concurrent reader (the console's
    poll) can make the unlink fail or the schema script hit a lock."""
    for i in range(attempts):
        try:
            return _reset_once(path)
        except (OSError, sqlite3.OperationalError):
            if i == attempts - 1:
                raise
            time.sleep(delay_s)


def _reset_once(path):
    path = Path(path)
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(path) + suffix)
        if p.exists():
            p.unlink()
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
        for (lid, name, company, city, product, value, stage, owner, last, notes) in seed.LEADS:
            email = f"{name.lower().replace(' ', '.')}@{''.join(c for c in company.lower() if c.isalnum())}.{config.EMAIL_TLD}"
            conn.execute(
                "INSERT INTO leads VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (lid, name, company, city, email, product, value, stage, owner, last, notes))
        conn.executemany(
            "INSERT INTO history (lead_id, date, kind, note) VALUES (?,?,?,?)", seed.HISTORY)
        conn.commit()
    finally:
        conn.close()


def get_lead(conn, lead_id):
    return conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()


def list_leads(conn):
    return conn.execute("SELECT * FROM leads ORDER BY id").fetchall()


def get_stale_leads(conn, days=config.STALE_DAYS, today=config.DEMO_TODAY):
    cutoff = (today - timedelta(days=days)).isoformat()
    return conn.execute(
        "SELECT * FROM leads WHERE last_contact < ? ORDER BY id", (cutoff,)).fetchall()


def top_stale_by_value(conn, n=3, exclude=("L-013",)):
    rows = get_stale_leads(conn)
    rows = [r for r in rows if r["id"] not in exclude]
    rows.sort(key=lambda r: r["deal_value_inr"], reverse=True)
    return rows[:n]


def get_history(conn, lead_id):
    return conn.execute(
        "SELECT * FROM history WHERE lead_id=? ORDER BY date, id", (lead_id,)).fetchall()


def create_task(conn, lead_id, title, due_date=None):
    cur = conn.execute(
        "INSERT INTO tasks (lead_id, title, due_date) VALUES (?,?,?)", (lead_id, title, due_date))
    conn.commit()
    return cur.lastrowid


def list_tasks(conn):
    return conn.execute("SELECT * FROM tasks ORDER BY id").fetchall()


def queue_email(conn, lead_id, subject, body):
    cur = conn.execute(
        "INSERT INTO outbox (lead_id, subject, body, status) VALUES (?,?,?, 'pending')",
        (lead_id, subject, body))
    conn.commit()
    return cur.lastrowid


def transition_email(conn, email_id, from_status, to_status):
    if from_status not in VALID_STATUSES or to_status not in VALID_STATUSES:
        raise ValueError(f"invalid status: {from_status!r} -> {to_status!r}")
    cur = conn.execute(
        "UPDATE outbox SET status=? WHERE id=? AND status=?", (to_status, email_id, from_status))
    conn.commit()
    return cur.rowcount == 1


def list_outbox(conn):
    return conn.execute("SELECT * FROM outbox ORDER BY id").fetchall()


def flag_record(conn, lead_id, reason):
    cur = conn.execute("INSERT INTO flags (lead_id, reason) VALUES (?,?)", (lead_id, reason))
    conn.commit()
    return cur.lastrowid


def list_flags(conn):
    return conn.execute("SELECT * FROM flags ORDER BY id").fetchall()
