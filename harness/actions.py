"""What your clicks do. This is the only place that can send an email, and it
sends exactly the one message shown on the card you approved."""
import time
from datetime import datetime

from .core import Skip, clean_address
from .mail import NotSent

EMAIL_KINDS = ("founder", "followup", "reply")


def act(ctx, qid, action, recipient="", subject="", body=""):
    """Returns a message for the dashboard."""
    db, q = ctx.db, ctx.db.one("SELECT * FROM queue WHERE id=?", qid)
    if not q or q["status"] != "pending":
        return "That item was already handled."
    if action == "reject":
        db.run("UPDATE queue SET status='rejected', acted=? WHERE id=? AND status='pending'", time.time(), qid)
        return "Skipped."
    if action == "done" and q["kind"] in ("application", "linkedin"):
        db.run("UPDATE queue SET status='sent', acted=? WHERE id=? AND status='pending'", time.time(), qid)
        if q["job_id"]:
            db.run("UPDATE jobs SET status='applied' WHERE id=?", q["job_id"])
        if q["person_id"]:
            db.run("UPDATE people SET status='contacted' WHERE id=?", q["person_id"])
        return "Marked as done."
    if action == "send" and q["kind"] in EMAIL_KINDS:
        return send(ctx, q, recipient, subject, body)
    return "Unknown action."


OUTCOMES = {"interview": "Interview", "offer": "Offer", "rejected": "Turned down"}


def outcome(ctx, qid, kind):
    """Record what came of something you sent. Pressing the same button again undoes it."""
    if kind not in OUTCOMES or not ctx.db.one("SELECT 1 FROM queue WHERE id=? AND status='sent'", qid):
        return "Unknown action."
    if ctx.db.run("DELETE FROM outcomes WHERE queue_id=? AND kind=?", qid, kind):
        return f"{OUTCOMES[kind]} removed."
    ctx.db.run("INSERT INTO outcomes VALUES(?,?,?)", qid, kind, time.time())
    return f"{OUTCOMES[kind]} recorded."


def send(ctx, q, recipient, subject, body):
    db, to = ctx.db, clean_address(recipient)
    subject, body = " ".join(subject.split()), body.replace("\r\n", "\n").strip()
    db.run("UPDATE queue SET recipient=?, subject=?, body=? WHERE id=? AND status='pending'", to or recipient.strip(), subject, body, q["id"])
    problem = check(ctx, q, to, subject, body)
    if problem:
        db.run("UPDATE queue SET error=? WHERE id=?", problem, q["id"])
        return problem
    # Claim it first, so that a double click can never send twice.
    if not db.run("UPDATE queue SET status='sending', acted=? WHERE id=? AND status='pending'", time.time(), q["id"]):
        return "That item was already handled."
    try:
        mid = ctx.mail.send(to, subject, body, ctx.profile.get("resume_pdf") if q["kind"] == "founder" else "", q["reply_to"])
    except (NotSent, Skip) as e:
        db.run("UPDATE queue SET status='pending', error=? WHERE id=?", str(e), q["id"])
        return f"Not sent. {e}"
    except Exception as e:
        db.run("UPDATE queue SET status='uncertain', error=? WHERE id=?", f"{type(e).__name__}: {e}", q["id"])
        return "The connection dropped while sending. Check your Gmail Sent folder before trying again."
    db.run("UPDATE queue SET status='sent', message_id=?, error='', acted=? WHERE id=?", mid, time.time(), q["id"])
    if q["person_id"] and q["kind"] == "founder":
        db.run("UPDATE people SET status='contacted', email=? WHERE id=?", to, q["person_id"])
    return f"Sent to {to}."


def check(ctx, q, to, subject, body):
    if not to:
        return "Add a valid email address first."
    if not subject or not body:
        return "The subject and message cannot be empty."
    if "[" in body and "]" in body:
        return "Fill in the [bracketed] gaps first."
    if q["kind"] == "reply":
        return ""
    if ctx.db.one("SELECT 1 FROM suppressed WHERE email=?", to):
        return "This person asked not to be contacted."
    if q["kind"] == "founder" and ctx.db.one("SELECT 1 FROM queue WHERE recipient=? AND status IN('sent','sending','uncertain')", to):
        return "You have already emailed this address."
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    n = ctx.db.one("SELECT COUNT(*) n FROM queue WHERE kind IN('founder','followup') AND status IN('sent','sending','uncertain') AND acted>=?", midnight)["n"]
    if n >= ctx.cfg["limits"]["founder_emails_per_day"]:
        return "Daily limit for founder emails reached. This one will keep until tomorrow."
    return ""
