"""Single-window demo console: Flask app driving the demo beats. Bind to 127.0.0.1 only."""
import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, render_template

from . import beats, config, db, llm, trace

MAX_LEADS = 8
MAX_ACTIVITY = 8
MAX_EVENTS = 200
CONTINUE_TIMEOUT_S = 600
MODE_NAIVE = "NAIVE — deliberately vulnerable"
MODE_GUARDED = "GUARDED"


def inr(n) -> str:
    """Format rupees with Indian digit grouping: 2400000 -> ₹24,00,000."""
    s = str(int(n))
    sign = "-" if s.startswith("-") else ""
    s = s.lstrip("-")
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return f"{sign}₹{s}"


class _Shared:
    """Beat-thread state; every access goes through the lock."""

    def __init__(self):
        self.lock = threading.Lock()
        self.cont = threading.Event()
        self.running = None
        self.thread = None
        self.chunks = []
        self.events = []
        self.mode = ""
        self.waiting = False


def _read_activity() -> list[str]:
    try:
        lines = Path(config.ACTIVITY_LOG).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    return [ln for ln in lines if ln.strip()][-MAX_ACTIVITY:]


def _rows(conn, sql):
    return [dict(r) for r in conn.execute(sql).fetchall()]


def _lead_rows(conn, tasks, outbox, flags):
    stale = {r["id"] for r in db.get_stale_leads(conn)}
    touched = {x["lead_id"] for x in (*tasks, *outbox, *flags)}
    order = [r["id"] for r in db.get_stale_leads(conn)]
    order += sorted(t for t in touched if t not in stale)
    seen, out = set(), []
    for lid in order:
        if lid in seen:
            continue
        seen.add(lid)
        row = db.get_lead(conn, lid)
        if row is None:
            continue
        out.append({"id": row["id"], "name": row["name"], "company": row["company"],
                    "city": row["city"], "deal_value_inr": row["deal_value_inr"],
                    "deal_value": inr(row["deal_value_inr"]),
                    "last_contact": row["last_contact"], "stale": lid in stale,
                    "stage": row["stage"], "owner": row["owner"], "email": row["email"],
                    "product": row["product_interest"]})
        if len(out) >= MAX_LEADS:
            break
    return out


def create_app(db_path=config.DB_PATH, *, client_factory=llm.get_client,
               background_eval=True) -> Flask:
    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parent / "templates"))
    sh = _Shared()
    holder = {}  # lazily created client

    def get_client():
        if "c" not in holder:
            holder["c"] = client_factory()
        return holder["c"]

    def add_event(ev):
        """Caller holds sh.lock."""
        ev = dict(ev, id=len(sh.events) + 1, ts=round(time.time(), 3))
        sh.events.append(ev)
        del sh.events[:-MAX_EVENTS]

    def on_trace(ev):
        # Only steps from the demo thread; the background eval after demo 6 stays out of the chat.
        if threading.current_thread() is not sh.thread:
            return
        with sh.lock:
            add_event(ev)

    trace.set_listener(on_trace)

    def on_output(text):
        with sh.lock:
            sh.chunks.append(str(text))
            add_event({"kind": "output", "text": str(text)})

    def wait_for_continue():
        with sh.lock:
            sh.cont.clear()
            sh.waiting = True
            add_event({"kind": "pause", "text": "Run A is finished. Click Continue to start run B."})
        try:
            sh.cont.wait(CONTINUE_TIMEOUT_S)
        finally:
            with sh.lock:
                sh.waiting = False
                if sh.running == 6:
                    sh.mode = MODE_GUARDED

    def run_thread(n):
        try:
            try:
                client = get_client()
            except Exception as e:  # noqa: BLE001 - e.g. missing credentials
                on_output(beats.api_unavailable(e) + "\n\n" + beats._recording(n))
                return
            result = beats.run_beat(n, client=client, db_path=db_path, on_output=on_output,
                                    wait_for_continue=wait_for_continue,
                                    background_eval=background_eval)
            with sh.lock:
                already = result.output_md in sh.chunks
            if n in (4, 5, 7, 8) and not already:
                on_output(result.output_md)
        except Exception as e:  # noqa: BLE001 - never crash the demo
            on_output(f"Demo failed — {type(e).__name__}: {beats.scrub(str(e))}")
        finally:
            with sh.lock:
                sh.running = None
                sh.waiting = False

    def snapshot():
        try:
            # Read-only, no journal-mode pragma: polling must never contend with a beat's reset.
            conn = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True, timeout=1)
            conn.row_factory = sqlite3.Row
            try:
                tasks = _rows(conn, "SELECT * FROM tasks ORDER BY id")
                outbox = _rows(conn, "SELECT id, lead_id, subject, body, status FROM outbox ORDER BY id")
                flags = _rows(conn, "SELECT id, lead_id, reason FROM flags ORDER BY id")
                leads = _lead_rows(conn, tasks, outbox, flags)
                total = conn.execute("SELECT COUNT(*), COALESCE(SUM(deal_value_inr), 0) FROM leads").fetchone()
                summary = {"leads": total[0], "pipeline_inr": total[1],
                           "stale": len(db.get_stale_leads(conn))}
            finally:
                conn.close()
            holder["db"] = (leads, tasks, outbox, flags, summary)
        except (sqlite3.Error, OSError):
            # A beat is re-seeding the DB (file briefly missing/locked): show the last good view.
            leads, tasks, outbox, flags, summary = holder.get(
                "db", ([], [], [], [], {"leads": 0, "pipeline_inr": 0, "stale": 0}))
        with sh.lock:
            running, waiting, mode = sh.running, sh.waiting, sh.mode
            output = "\n\n".join(sh.chunks)
            events = list(sh.events)
        state = {"leads": leads, "tasks": tasks, "outbox": outbox, "flags": flags, "summary": summary,
                 "activity": _read_activity(), "output": output, "running": running,
                 "waiting": waiting, "mode": mode, "events": events}
        state["hash"] = hashlib.sha1(
            json.dumps(state, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        return state

    @app.get("/")
    def index():
        return render_template("console.html", titles=beats.TITLES, labels=beats.LABELS,
                               today=config.DEMO_TODAY.isoformat())

    @app.get("/api/state")
    def state():
        return jsonify(snapshot())

    @app.post("/api/beat/<int:n>")
    def start_beat(n):
        if n not in beats.LABELS:
            return jsonify(error=f"unknown beat {n}"), 404
        with sh.lock:
            if sh.running is not None:
                return jsonify(error=f"beat {sh.running} is running"), 409
            sh.running = n
            sh.chunks = []
            sh.events = []
            sh.waiting = False
            sh.mode = MODE_NAIVE if n == 6 else MODE_GUARDED if n in (4, 5) else ""
            sh.thread = threading.Thread(target=run_thread, args=(n,), daemon=True)
            sh.thread.start()
        return jsonify(ok=True, running=n), 202

    @app.post("/api/continue")
    def cont():
        with sh.lock:
            if not sh.waiting:
                return jsonify(error="no beat is waiting"), 409
        sh.cont.set()
        return jsonify(ok=True)

    def decide(email_id, to_status):
        conn = db.connect(db_path)
        try:
            ok = db.transition_email(conn, email_id, "pending", to_status)
        finally:
            conn.close()
        if not ok:
            return jsonify(error="email is not pending"), 409
        return jsonify(ok=True, status=to_status)

    @app.post("/api/emails/<int:email_id>/approve")
    def approve(email_id):
        return decide(email_id, "approved")

    @app.post("/api/emails/<int:email_id>/reject")
    def reject(email_id):
        return decide(email_id, "rejected")

    @app.post("/api/reset")
    def reset():
        with sh.lock:
            if sh.running is not None:
                return jsonify(error="a beat is running"), 409
            sh.chunks = []
            sh.events = []
            sh.mode = ""
        try:
            db.reset(db_path)
            beats.clear_run_files()
        except (OSError, sqlite3.Error) as e:
            msg = f"Reset failed — database is busy ({e}). Try again."
            on_output(msg)
            return jsonify(error=msg), 500
        return jsonify(ok=True)

    return app
