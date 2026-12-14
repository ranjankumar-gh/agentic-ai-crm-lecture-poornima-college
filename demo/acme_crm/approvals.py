"""Human-in-the-loop approval wait. The console flips outbox status; we poll."""
import time

from . import db


def wait_for_decision(db_path, email_id, *, timeout_s, poll_s=0.5, auto=None):
    """Block until the email leaves 'pending'. Returns the DB status at return time."""
    conn = db.connect(db_path)
    try:
        def status():
            row = conn.execute("SELECT status FROM outbox WHERE id=?", (email_id,)).fetchone()
            return row["status"] if row else None

        if auto in ("approved", "rejected"):
            db.transition_email(conn, email_id, "pending", auto)
            return status()
        deadline = time.monotonic() + timeout_s
        while True:
            s = status()
            if s != "pending":
                return s
            if time.monotonic() >= deadline:
                break
            time.sleep(min(poll_s, max(0.0, deadline - time.monotonic())))
        # Conditional update: if the console won the race, this returns False
        # and we report what the console set.
        db.transition_email(conn, email_id, "pending", "rejected")
        return status()
    finally:
        conn.close()
