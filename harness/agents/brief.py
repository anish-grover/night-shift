"""Your morning list, end-of-day brief and Sunday review, plus the daily backup.
Everything is counted from the database, so it cannot exaggerate."""
import subprocess, sys
from datetime import datetime, timedelta
from pathlib import Path

from ..core import ROOT, Skip
from ..mail import NotSent

TEAMS = {
    "Web": ["careers", "webscout", "checker"],
    "Email": ["boards", "founders", "contacts", "inbox"],
    "LinkedIn": ["linkedin"],
    "Scoring and writing": ["matcher", "writer", "forms"],
}
FOLDER = ROOT / "data" / "briefs"


def compose(ctx, day):
    """Build the brief for one day, given as a datetime."""
    db, a = ctx.db, day.replace(hour=0, minute=0, second=0, microsecond=0)
    span = (a.timestamp(), (a + timedelta(days=1)).timestamp())
    n = lambda sql, *args: db.one(sql, *args)[0] or 0
    floor = ctx.cfg["limits"]["min_score"]
    out = [f"# Internship brief, {a:%A} {a.day} {a:%B %Y}", "", "## What you did"]
    kinds = {"application": "applications submitted", "founder": "founder emails sent", "followup": "follow-ups sent",
             "reply": "replies answered", "linkedin": "LinkedIn messages sent"}
    acted = {r["kind"]: r["n"] for r in db.q("SELECT kind, COUNT(*) n FROM queue WHERE status='sent' AND acted>=? AND acted<? GROUP BY kind", *span)}
    out += [f"- {v} {kinds[k]}" for k, v in acted.items()] or ["- Nothing was submitted or sent today."]

    found = n("SELECT COUNT(*) FROM jobs WHERE found>=? AND found<?", *span)
    good = n("SELECT COUNT(*) FROM jobs WHERE found>=? AND found<? AND score>=?", *span, floor)
    out += ["", "## What the agents did", f"- Found {found} new openings, {good} of them a good fit ({floor} or higher)"]
    people = {r["kind"]: r["n"] for r in db.q("SELECT kind, COUNT(*) n FROM people WHERE found>=? AND found<? GROUP BY kind", *span)}
    out.append(f"- Found {people.get('recruiter', 0)} recruiters or managers and {people.get('founder', 0)} founders")
    drafts = db.one("SELECT COUNT(*) n, SUM(kind='application') a, SUM(kind='linkedin') l, SUM(kind IN('founder','followup','reply')) e FROM queue WHERE created>=? AND created<?", *span)
    out.append(f"- Drafted {drafts['a'] or 0} applications, {drafts['l'] or 0} LinkedIn notes and {drafts['e'] or 0} emails")
    for team, names in TEAMS.items():
        parts = []
        for name in names:
            r = db.one("SELECT COUNT(*) n, SUM(ok=0) bad FROM runs WHERE agent=? AND started>=? AND started<?", name, *span)
            last = db.one("SELECT ok, note FROM runs WHERE agent=? AND started>=? AND started<? ORDER BY id DESC LIMIT 1", name, *span)
            state = "did not run" if not last else {1: f"{r['n']} runs", 2: last["note"], 0: f"failing: {last['note']}"}[last["ok"]]
            parts.append(f"{name}: {state}" + (f", {r['bad']} errors" if last and last["ok"] == 1 and r["bad"] else ""))
        out.append(f"- **{team}** - " + "; ".join(parts))

    out += ["", "## Best new openings"]
    best = db.q("SELECT * FROM jobs WHERE found>=? AND found<? AND score>=? ORDER BY score DESC LIMIT 5", *span, floor)
    out += [f"- {j['score']}/100 {j['title']} at {j['company'] or 'unknown company'}, {j['location'] or 'location not given'}: {j['url']}" for j in best] or ["- None today."]

    waiting = db.one("""SELECT SUM(kind='reply') r, SUM(kind='application') apps,
        SUM(kind='application' AND id IN(SELECT queue_id FROM forms WHERE state='ready')) ready,
        SUM(kind IN('founder','followup')) e, SUM(kind='linkedin') l FROM queue WHERE status='pending'""")
    out += ["", "## Waiting for you", f"- {waiting['r'] or 0} replies to answer",
            f"- {waiting['apps'] or 0} applications, {waiting['ready'] or 0} of them with a form the harness can fill in",
            f"- {waiting['e'] or 0} emails and {waiting['l'] or 0} LinkedIn notes to approve"]
    spend = db.one("SELECT usd, searches FROM spend WHERE day=?", f"{a:%Y-%m-%d}")
    out += ["", f"Estimated AI use: ${spend['usd'] if spend else 0:.2f}. Dashboard: http://localhost:8080"]
    return "\n".join(out)


ORDER = "CASE kind WHEN 'reply' THEN 0 WHEN 'application' THEN 1 WHEN 'founder' THEN 2 WHEN 'followup' THEN 3 ELSE 4 END"
DO = {"reply": "Answer", "application": "Apply", "founder": "Approve email", "followup": "Approve follow-up", "linkedin": "Send LinkedIn note"}


def morning(ctx, now):
    """The five things most worth your time, short enough for a phone."""
    items = ctx.db.q(f"SELECT * FROM queue WHERE status='pending' ORDER BY {ORDER}, score DESC, created LIMIT 5")
    total = ctx.db.one("SELECT COUNT(*) n FROM queue WHERE status='pending'")["n"]
    new = ctx.db.one("SELECT COUNT(*) n FROM jobs WHERE found>=? AND score>=?", (now - timedelta(days=1)).timestamp(), ctx.cfg["limits"]["min_score"])["n"]
    out = [f"# Internship morning, {now:%A} {now.day} {now:%B}", "", f"{new} new good matches in the last 24 hours. {total} items waiting for you.", ""]
    for i, q in enumerate(items, 1):
        fit = f" (fit {q['score']}, ATS {'not scored' if q['ats'] is None else q['ats']})" if q["kind"] == "application" else ""
        out.append(f"{i}. {DO[q['kind']]}: {q['title']}{fit}" + (f"\n   {q['link']}" if q["link"] else ""))
    return "\n".join(out + ([] if items else ["Nothing to do this morning."]) + ["", "Approve on your computer: http://localhost:8080"])


def minutes(times, gap=300):
    """Time on the dashboard: gaps between page loads and clicks, ignoring any over 5 minutes."""
    return round(sum(b - a for a, b in zip(times, times[1:]) if b - a <= gap) / 60)


def review(ctx, end):
    """The Sunday review of the seven days before `end`, beside the seven days before that."""
    db, week = ctx.db, timedelta(days=7)

    def count(a, b):
        span = (a.timestamp(), b.timestamp())
        n = lambda sql, *args: db.one(sql, *args)[0] or 0
        acted = lambda kind: n("SELECT COUNT(*) FROM queue WHERE status='sent' AND kind=? AND acted>=? AND acted<?", kind, *span)
        result = lambda kind: n("SELECT COUNT(*) FROM outcomes WHERE kind=? AND at>=? AND at<?", kind, *span)
        return {"Matching jobs found": n("SELECT COUNT(*) FROM jobs WHERE found>=? AND found<? AND score>=?", *span, ctx.cfg["limits"]["min_score"]),
                "Applications submitted": acted("application"), "Founder emails sent": acted("founder"), "LinkedIn messages sent": acted("linkedin"),
                "Founder replies": result("reply"), "Interviews": result("interview"), "Offers": result("offer"),
                "Minutes on the dashboard": minutes([r["at"] for r in db.q("SELECT at FROM visits WHERE at>=? AND at<? ORDER BY at", *span)])}

    this, last = count(end - week, end), count(end - 2 * week, end - week)
    out = [f"# Weekly review, {end - week:%d %b} to {end:%d %b %Y}", "", "## This week (the week before)"]
    out += [f"- {k}: {v} ({last[k]})" for k, v in this.items()]

    until = end.timestamp()
    sent = db.one("SELECT COUNT(*) n FROM queue WHERE kind='founder' AND status='sent' AND acted<?", until)["n"]
    got = {r["kind"]: r["n"] for r in db.q("SELECT kind, COUNT(*) n FROM outcomes WHERE at<? GROUP BY kind", until)}
    replies, talks = got.get("reply", 0), got.get("interview", 0)
    goal = ctx.cfg["search"]["goal"]
    out += ["", "## Overall", f"- Founder reply rate: {f'{replies / sent:.0%}, {replies} of {sent}' if sent else 'no emails sent yet'}",
            f"- Interviews: {talks} of the {goal['interviews']} you want by {goal['by']}", f"- Offers: {got.get('offer', 0)}"]

    src = db.q("SELECT source, COUNT(*) n FROM jobs WHERE found>=? AND found<? AND score>=? GROUP BY source ORDER BY n DESC LIMIT 5",
               (end - week).timestamp(), until, ctx.cfg["limits"]["min_score"])
    out += ["", "## Where good matches came from"] + ([f"- {r['source'] or 'unknown'}: {r['n']}" for r in src] or ["- No good matches this week."])

    tips = []
    if sent >= 40 and replies < 2:
        tips.append(f"Rewrite the founder email: {sent} sent and {replies} replies.")
    waiting = db.one("SELECT COUNT(*) n FROM queue WHERE status='pending' AND created<?", (end - timedelta(days=3)).timestamp())["n"]
    if waiting:
        tips.append(f"Clear or reject {waiting} drafts that have waited over 3 days.")
    if not this["Matching jobs found"]:
        tips.append("No good matches: add more job alerts or company feeds.")
    if this["Minutes on the dashboard"] > 105:
        tips.append("You spent over 15 minutes a day here. Raise min_score in config.yaml to see fewer drafts.")
    return "\n".join(out + ["", "## Change next week"] + ([f"- {t}" for t in tips] or ["- Nothing stands out. Keep going."]))


def ran(ctx, a, b):
    return ctx.db.one("SELECT 1 FROM runs WHERE agent<>'brief' AND started>=? AND started<?", a.timestamp(), b.timestamp())


def deliver(ctx, key, name, text):
    """Save it, email it to you and notify, once. If Gmail certainly did not send it, the next run tries again."""
    if ctx.db.one("SELECT 1 FROM seen WHERE key=?", key):
        return 0
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / f"{name}.md").write_text(text)
    title = text.splitlines()[0].lstrip("# ")
    try:
        ctx.mail.send_self(title, text)
    except Skip:
        pass                                 # Gmail not connected: the file and dashboard still have it
    except NotSent:
        raise
    except Exception as e:                   # it may have arrived, so do not repeat it
        print("Brief email uncertain:", type(e).__name__, flush=True)
    ctx.db.run("INSERT OR IGNORE INTO seen VALUES(?)", key)
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", f'display notification "Ready at localhost:8080" with title "{title}"'], capture_output=True, timeout=10)
    return 1


def brief(ctx):
    now, made, day = datetime.now(), 0, timedelta(days=1)
    ctx.db.backup(Path(ctx.db.path).parent / "backups")
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if ctx.cfg["morning_hour"] <= now.hour < 14:
        made += deliver(ctx, f"morning:{now:%Y-%m-%d}", f"{now:%Y-%m-%d}-morning", morning(ctx, now))
    for d in [today - day] + ([today] if now.hour >= ctx.cfg["brief_hour"] else []):   # yesterday, in case the computer was asleep
        if ran(ctx, d, d + day):
            made += deliver(ctx, f"brief:{d:%Y-%m-%d}", f"{d:%Y-%m-%d}", compose(ctx, d))
    end = today - day * ((now.weekday() - 6) % 7) + timedelta(hours=18)                # the latest Sunday, 18:00
    if end > now:
        end -= 7 * day
    if ran(ctx, end - 7 * day, end):
        made += deliver(ctx, f"review:{end:%Y-%m-%d}", f"{end:%Y-%m-%d}-week", review(ctx, end))
    return made
