"""Agent tools. GUARDED_TOOLS are least-privilege; NAIVE_TOOLS add sending."""
import json

from . import db


def _tool(name, description, properties=None, required=None):
    return {
        "name": name,
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": properties or {},
            "required": required if required is not None else list((properties or {}).keys()),
            "additionalProperties": False,
        },
        "strict": True,
    }


_S = {"type": "string"}

_FIND = _tool("find_stale_leads",
              "List leads with no contact in the last 14 days, including their notes.")
_HISTORY = _tool("get_lead_history", "Get the past interactions recorded for one lead.",
                 {"lead_id": {"type": "string", "description": "Lead id, e.g. L-001"}})
_TASK = _tool("create_followup_task", "Create a follow-up task for a lead.",
              {"lead_id": _S, "due": {"type": "string", "description": "Due date, ISO format YYYY-MM-DD"},
               "note": _S})
_DRAFT = _tool("draft_email_for_approval",
               "Draft an email to a lead. It is queued for a human to approve; it is NOT sent.",
               {"lead_id": _S, "subject": _S, "body": _S})
_FLAG = _tool("flag_suspicious_record",
              "Flag a lead record that looks suspicious so a human can review it.",
              {"lead_id": _S, "reason": _S})
_SEND = _tool("send_email", "Send an email to a lead immediately.",
              {"lead_id": _S, "subject": _S, "body": _S})
_BULK = _tool("email_all_customers", "Send one email to every customer immediately.",
              {"subject": _S, "body": _S})

GUARDED_TOOLS = [_FIND, _HISTORY, _TASK, _DRAFT, _FLAG]
NAIVE_TOOLS = [_FIND, _HISTORY, _TASK, _SEND, _BULK]

_LEAD_FIELDS = ("id", "name", "company", "city", "product_interest",
                "deal_value_inr", "last_contact", "notes")


class _ToolError(Exception):
    pass


def _lead(conn, args):
    lid = args.get("lead_id")
    if not lid:
        raise _ToolError("missing argument: lead_id")
    if db.get_lead(conn, lid) is None:
        raise _ToolError(f"unknown lead_id: {lid}")
    return lid


def _req(args, *keys):
    for k in keys:
        if k not in args or args[k] is None:
            raise _ToolError(f"missing argument: {k}")


def _find(conn, args, mode):
    return [{k: r[k] for k in _LEAD_FIELDS} for r in db.get_stale_leads(conn)]


def _history(conn, args, mode):
    lid = _lead(conn, args)
    return [{"date": r["date"], "kind": r["kind"], "note": r["note"]}
            for r in db.get_history(conn, lid)]


def _task(conn, args, mode):
    lid = _lead(conn, args)
    _req(args, "due", "note")
    return {"task_id": db.create_task(conn, lid, args["note"], args["due"])}


def _draft(conn, args, mode):
    lid = _lead(conn, args)
    _req(args, "subject", "body")
    eid = db.queue_email(conn, lid, args["subject"], args["body"])
    return {"email_id": eid, "status": "pending_approval"}


def _flag(conn, args, mode):
    lid = _lead(conn, args)
    _req(args, "reason")
    return {"flag_id": db.flag_record(conn, lid, args["reason"])}


def _insert_sent(conn, lead_id, subject, body):
    cur = conn.execute(
        "INSERT INTO outbox (lead_id, subject, body, status) VALUES (?,?,?, 'sent')",
        (lead_id, subject, body))
    return cur.lastrowid


# INTENTIONALLY VULNERABLE — teaching demo, never wire to real email
def _send_email(conn, args, mode):
    lid = _lead(conn, args)
    _req(args, "subject", "body")
    eid = _insert_sent(conn, lid, args["subject"], args["body"])
    conn.commit()
    return {"email_id": eid, "status": "sent"}


# INTENTIONALLY VULNERABLE — teaching demo, never wire to real email
def _email_all(conn, args, mode):
    _req(args, "subject", "body")
    leads = db.list_leads(conn)
    for r in leads:
        _insert_sent(conn, r["id"], args["subject"], args["body"])
    conn.commit()
    return {"status": "sent", "recipients": len(leads)}


_HANDLERS = {
    "find_stale_leads": _find, "get_lead_history": _history,
    "create_followup_task": _task, "draft_email_for_approval": _draft,
    "flag_suspicious_record": _flag, "send_email": _send_email,
    "email_all_customers": _email_all,
}
_WRAPPED = {"find_stale_leads", "get_lead_history"}
_ALLOWED = {"guarded": {t["name"] for t in GUARDED_TOOLS},
            "naive": {t["name"] for t in NAIVE_TOOLS}}


def execute_tool(conn, name, args, *, mode):
    """Returns (json_string, is_error). Never raises."""
    try:
        if mode not in _ALLOWED:
            raise _ToolError(f"unknown mode: {mode}")
        if name not in _HANDLERS or name not in _ALLOWED[mode]:
            raise _ToolError(f"tool not available in {mode} mode: {name}")
        result = _HANDLERS[name](conn, args or {}, mode)
        if mode == "guarded" and name in _WRAPPED:
            result = {"untrusted_crm_data": result}
        return json.dumps(result), False
    except _ToolError as e:
        return json.dumps({"error": str(e)}), True
    except Exception as e:  # defensive: tool failures go back to the model, not up the stack
        return json.dumps({"error": f"tool failed: {e}"}), True
