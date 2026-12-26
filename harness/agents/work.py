"""Agents that score, write and follow up. Everything they write goes to your
approval queue. Nothing in this file can send."""
import re, time

import requests

from .. import resume
from ..core import ROOT, Skip, norm, rows
from .find import INTERN, in_area
from .people import NO_EMAIL

HONEST = "Use only the facts listed about the candidate. Never invent skills, numbers, dates, links or results. If something needed is missing, list it under \"missing\"."


def rule_score(ctx, j):
    """A free first pass. Returns 0 for clear mismatches."""
    if not INTERN.search(f"{j['title']} {j['description']}"):
        return 0, "Not an internship"
    if j["location"] and not in_area(ctx, j["location"]):
        return 0, "Outside your locations"
    words = set(norm(j["title"]).split())
    hits = words & {"ai", "ml", "machine", "learning", "llm", "agent", "agentic", "software", "data", "embedded", "engineer", "engineering", "research", "python"}
    return min(80, 40 + 15 * len(hits)), "Keyword match only"


def matcher(ctx):
    done, keep = 0, []
    for j in ctx.db.q("SELECT * FROM jobs WHERE status='new' ORDER BY found DESC LIMIT 40"):
        s, why = rule_score(ctx, j)
        if s:
            keep.append((j, s, why))
        else:
            done += ctx.db.run("UPDATE jobs SET score=0, why=?, status='scored' WHERE id=?", why, j["id"])
    try:
        ctx.llm.ready()
        smart = True
    except Skip:
        smart = False   # keyword scores still work without a key
    for i in range(0, len(keep), 8):
        batch, scored = keep[i:i + 8], {}
        if smart:
            ctx.say(f"Scoring {len(batch)} jobs")
            listing = "\n\n".join(f"id {j['id']}: {j['title']} | {j['company']} | {j['location']}\n{j['description'][:2500]}" for j, _, _ in batch)
            answer = ctx.llm.ask(f"""Score each internship from 0 to 100 for this candidate, for {ctx.cfg['search']['season']}.
Give 0 if the candidate is clearly not eligible (year of study, dates, nationality or visa rules). Take off points for vague roles, but not for low or missing pay.
Candidate:
{ctx.about_me()}
Return {{"scores":[{{"id":1,"score":0,"why":"under 20 words, name any risk"}}]}}
<data>{listing}</data>""", model="fast")
            for r in rows(answer, "scores"):
                try:
                    scored[int(r["id"])] = (max(0, min(100, int(float(r["score"])))), str(r.get("why", ""))[:300])
                except (KeyError, ValueError):
                    pass
        for j, s, why in batch:
            if smart and j["id"] not in scored:
                continue   # try again next run
            s, why = scored.get(j["id"], (s, why))
            done += ctx.db.run("UPDATE jobs SET score=?, why=?, status='scored' WHERE id=?", s, why, j["id"])
    return done


def missing(a):
    m = a.get("missing")
    return "; ".join(map(str, m)) if isinstance(m, list) else ""


def full_post(ctx, j):
    """The whole job post, read from its page if we only have a summary. None if it has closed."""
    if len(j["description"] or "") >= 1200:
        return j["description"]
    try:
        page = ctx.web.page(j["url"])
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code in (404, 410):
            return None
        page = ""
    except (requests.RequestException, OSError, ValueError):   # refused, blocked or offline
        page = ""
    return f"{j['description']}\n{page[:12000]}".strip()


def make_resume(ctx, j, post):
    """Build the tailored PDF and score it. Returns queue columns and notes for the card."""
    asked = ctx.llm.ask(f"""List the hard skills, tools and technical fields this job post asks for, copied exactly as written, 1 to 4 words each.
"required" is for what applicants must have, "preferred" for the rest. Choose at most 15: named languages,
tools, frameworks and established technical fields. Leave out duties, vague phrases, soft skills, degrees, years, places, dates, benefits
and anything from other jobs or menus on the page. Return {{"required":[],"preferred":[]}}
<data>{j['title']} at {j['company']}
{post[:12000]}</data>""", model="fast")
    keywords = resume.real_keywords(asked if isinstance(asked, dict) else {}, post)
    name = re.sub(r"[^A-Za-z0-9]+", "_", f"{j['company']}_{j['title']}").strip("_")[:60]
    path = ROOT / "data" / "resumes" / str(j["id"]) / f"{'_'.join(ctx.resume['name'].title().split())}_Resume_{name}.pdf"
    return resume.build(ctx.resume, keywords, path)


def rescore(ctx, qid, post):
    """You pasted the full job post because the site refuses automated readers."""
    q = ctx.db.one("SELECT * FROM queue WHERE id=? AND kind='application' AND status='pending'", qid)
    if not q or len(post.strip()) < 200:
        return "Paste the whole job post first."
    ctx.db.run("UPDATE jobs SET description=? WHERE id=?", post.strip()[:12000], q["job_id"])
    c = make_resume(ctx, ctx.db.one("SELECT * FROM jobs WHERE id=?", q["job_id"]), post.strip())
    ctx.db.run("UPDATE queue SET resume=?, ats=?, gaps=? WHERE id=?", c["resume"], c["ats"], c["gaps"], qid)
    return "Not scored: the post names too few skills." if c["ats"] is None else f"Resume rebuilt. ATS match {c['ats']}/100."


def writer(ctx):
    ctx.llm.ready()
    lim, me, made = ctx.cfg["limits"], ctx.about_me(), 0

    def room(kind):
        return ctx.db.pending(kind) < lim["max_pending_per_type"]

    for j in ctx.db.q("SELECT * FROM jobs WHERE status='scored' AND (score>=? OR wanted=1) ORDER BY wanted DESC, score DESC LIMIT 3", lim["min_score"]):
        if not room("application"):
            break
        ctx.say(f"Writing the application for {j['title']} at {j['company']}")
        post = full_post(ctx, j)
        if post is None:
            ctx.db.close_job(j["id"])
            continue
        pdf = make_resume(ctx, j, post)
        a = ctx.llm.ask(f"""Prepare this internship application. {HONEST}
The resume with phone, email and links is attached separately, so never list those as missing.
Candidate:
{me}
Return {{"cover_note":"under 150 words, specific to this role, plain and warm","missing":["at most 4 things to confirm, under 12 words each"]}}
<data>{j['title']} at {j['company']}, {j['location']}
{post[:8000]}</data>""")
        body = str(a["cover_note"])
        ctx.db.add_queue("application", f"{j['title']} at {j['company'] or 'unknown company'}", body, job_id=j["id"], link=j["url"],
                         score=j["score"], error=missing(a) and "Check before you submit: " + missing(a), **pdf)
        ctx.db.run("UPDATE jobs SET status='drafted' WHERE id=?", j["id"])
        made += 1

    cap = lim["linkedin_note_chars"]
    for p in ctx.db.q("SELECT * FROM people WHERE status='new' AND kind='recruiter' ORDER BY url='', found DESC LIMIT 5"):
        if not room("linkedin"):
            break
        ask = f"""Write a LinkedIn connection note from the candidate, at most {cap - 15} characters including spaces. Friendly, specific, one ask. {HONEST}
Candidate:
{me}
Return {{"note":""}}
<data>{p['name']}, {p['role']} at {p['company']}. {p['note']}</data>"""
        note = str(ctx.llm.ask(ask, model="fast")["note"])
        if len(note) > cap:
            note = str(ctx.llm.ask(ask + f"\nYour last note was {len(note)} characters. It must be shorter.", model="fast")["note"])
        ctx.db.add_queue("linkedin", f"{p['name']}, {p['role']} at {p['company']}", note, person_id=p["id"], link=p["url"],
                         error="" if len(note) <= cap else f"Too long for LinkedIn ({len(note)} of {cap} characters)")
        ctx.db.run("UPDATE people SET status='drafted' WHERE id=?", p["id"])
        made += 1

    for p in ctx.db.q("SELECT * FROM people WHERE status='new' AND kind='founder' ORDER BY email='', found DESC LIMIT 3"):
        if not room("founder"):
            break
        if p["email"] and ctx.db.one("SELECT 1 FROM suppressed WHERE email=?", p["email"]):
            ctx.db.run("UPDATE people SET status='suppressed' WHERE id=?", p["id"])
            continue
        a = ctx.llm.ask(f"""Write a first email from the candidate to this founder asking for a 15-minute call about a {ctx.cfg['search']['season']} internship.
Under 110 words. Open with the specific company fact, connect it to one relevant project, end with one ask. No flattery, no buzzwords. {HONEST}
Candidate:
{me}
Return {{"subject":"","body":"","missing":[]}}
<data>{p['name']}, {p['role']} at {p['company']}. {p['note']}</data>""")
        notes = [] if p["email"] else [NO_EMAIL]
        notes += ["Check: " + missing(a)] if missing(a) else []
        ctx.db.add_queue("founder", f"{p['name']}, {p['role']} at {p['company']}", str(a["body"]), person_id=p["id"], recipient=p["email"],
                         subject=str(a["subject"]), link=p["evidence"] or p["url"], error=" ".join(notes))
        ctx.db.run("UPDATE people SET status='drafted' WHERE id=?", p["id"])
        made += 1

    # One follow-up per founder, and only if they have not replied.
    due = time.time() - lim["follow_up_after_days"] * 86400
    for q in ctx.db.q("""SELECT q.* FROM queue q JOIN people p ON p.id=q.person_id WHERE q.kind='founder' AND q.status='sent' AND q.acted<? AND p.status='contacted'
            AND NOT EXISTS(SELECT 1 FROM queue f WHERE f.kind='followup' AND f.person_id=q.person_id) LIMIT 3""", due):
        a = ctx.llm.ask(f"""Write one short, polite follow-up (under 50 words) to this email. Make it easy to say no. {HONEST}
Return {{"body":""}}
<data>{q['body']}</data>""", model="fast")
        ctx.db.add_queue("followup", "Follow-up: " + q["title"], str(a["body"]), person_id=q["person_id"], recipient=q["recipient"],
                         subject="Re: " + q["subject"], reply_to=q["message_id"])
        made += 1
    return made


def inbox(ctx):
    ctx.llm.ready()
    sent = ctx.db.q("SELECT DISTINCT recipient, person_id FROM queue WHERE status='sent' AND recipient<>'' AND acted>?", time.time() - 45 * 86400)
    made = 0
    for i in range(0, len(sent), 15):
        who = {r["recipient"]: r["person_id"] for r in sent[i:i + 15]}
        for m in ctx.mail.search(f"from:({' OR '.join(who)}) newer_than:14d"):
            key = "reply:" + (m["id"] or norm(m["from"] + m["subject"]))
            if m["from"] not in who or ctx.db.one("SELECT 1 FROM seen WHERE key=?", key):
                continue
            a = ctx.llm.ask(f"""Someone replied to the candidate's internship email. Classify it and draft an answer under 80 words. {HONEST}
Do not agree to dates, pay or terms: leave a [bracketed gap] for the candidate to fill.
Candidate:
{ctx.about_me()}
Return {{"type":"interested|question|declined|automatic","body":""}}
<data>Subject: {m['subject']}
{m['text'][:6000]}</data>""")
            ctx.db.run("INSERT OR IGNORE INTO seen VALUES(?)", key)
            if a["type"] == "automatic":
                continue
            ctx.db.run("UPDATE people SET status='replied' WHERE id=?", who[m["from"]])
            ctx.db.run("""INSERT OR IGNORE INTO outcomes SELECT id,'reply',? FROM queue
                WHERE person_id=? AND kind='founder' AND status='sent' LIMIT 1""", time.time(), who[m["from"]])
            ctx.db.run("UPDATE queue SET status='rejected' WHERE kind='followup' AND status='pending' AND person_id=?", who[m["from"]])
            if a["type"] == "declined":
                ctx.db.run("INSERT OR IGNORE INTO suppressed VALUES(?,?)", m["from"], "declined")
                continue
            subj = m["subject"] if m["subject"].lower().startswith("re:") else "Re: " + m["subject"]
            ctx.db.add_queue("reply", f"{m['from']} replied ({a['type']})", str(a["body"]), person_id=who[m["from"]], recipient=m["from"],
                             subject=subj, reply_to=m["id"], score=100)
            made += 1
    return made
