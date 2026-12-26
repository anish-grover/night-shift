"""Invented sample data for `python run.py demo`."""
import json, time

from . import resume
from .core import ROOT
from .mail import Mail, NotSent


class NoMail(Mail):
    def send(self, *a, **k):
        raise NotSent("This is the sample dashboard, so nothing is sent.")


MORE = [   # title, company, place, fit, what the post asks for, why
    ("Machine learning intern", "Saffron Grid", "Dubai", 86, ["PyTorch", "Time-series forecasting", "Docker", "Kubernetes"], "Forecasting work on small solar sites matches your meter project"),
    ("AI product intern", "Majlis Health", "Abu Dhabi", 78, ["AI agents", "FastAPI", "PostgreSQL"], "Clinic booking tools match your last internship"),
    ("Computer vision intern", "Oryx Mobility", "Dubai", 74, ["Computer Vision", "Python", "C++"], "Street-scene models match your skills; they also want C++"),
    ("Data analyst intern", "Falaj Water", "Al Ain", 41, ["SQL", "Power BI"], "Mostly reporting work, and it starts in January"),
    ("Marketing intern", "Palmline", "Sharjah", 23, ["Copywriting"], "Not an engineering role"),
]


def fill(ctx):
    ctx.mail, db, now = NoMail(), ctx.db, time.time()
    db.add_job("AI Agent Intern, Summer 2027", "https://example.com/jobs/1", "Example Robotics", "Dubai", "", "web search")
    db.add_job("Machine Learning Intern", "https://example.com/jobs/2", "Sample Health", "Abu Dhabi", "", "internshala.com")
    db.run("UPDATE jobs SET score=72, why='Agent work matches; visa support not stated', status='drafted' WHERE id=1")
    db.run("UPDATE jobs SET score=58, why='Six-month minimum clashes with your dates', status='scored' WHERE id=2")
    db.add_person("Sam Sample", "Sample Labs", "founder", "Co-founder", evidence="https://example.com/about", contact="hello@example.com", note="Launched a scheduling agent for clinics this month.")
    db.add_person("Riya Example", "Example Robotics", "recruiter", "Talent Partner", note="Hiring for the summer intern group.")
    db.run("UPDATE people SET status='drafted'")
    db.add_queue("application", "AI Agent Intern, Summer 2027 at Example Robotics", "I'm an engineering undergraduate who builds agentic AI systems. My rehabilitation tracker placed 2nd in a national student contest.", job_id=1, link="https://example.com/jobs/1", score=72, error="Check before you submit: visa sponsorship; exact start date")
    db.add_queue("founder", "Sam Sample, Co-founder at Sample Labs", "Hi Sam,\n\nI saw that Sample Labs launched a scheduling agent for clinics. I'm an engineering undergraduate, and my rehabilitation tracker placed 2nd in a national student contest.\n\nI'd like to intern with you in Dubai from May to August 2027. Could we talk for 15 minutes next week?\n\nAlex", person_id=1, recipient="hello@example.com", subject="Summer intern for your clinic agent", link="https://example.com/about")
    db.add_queue("linkedin", "Riya Example, Talent Partner at Example Robotics", "Hi Riya, I build agentic AI systems and just applied for your summer AI intern role in Dubai. Could I ask you one question about the team?", person_id=2)
    for title, company, place, score, ask, why in MORE:
        url = f"https://example.com/jobs/{company.split()[0].lower()}"
        db.add_job(title, url, company, place, f"We need: {', '.join(ask)}.", "web search")
        job = db.one("SELECT MAX(id) FROM jobs")[0]
        db.run("UPDATE jobs SET score=?, why=?, status=?, live='open' WHERE id=?", score, why, "drafted" if score >= 65 else "scored", job)
        if score >= 65:
            db.add_queue("application", f"{title} at {company}", f"Hello {company} team,\n\n{why}. I would like to spend May to August 2027 working with you in {place}.\n\nAlex", job_id=job, link=url, score=score)
            made = resume.build(ctx.resume, {"required": ask, "preferred": []}, ROOT / "data" / "resumes" / f"demo-{job}" / "Alex_Example_Resume.pdf")
            db.run("UPDATE queue SET resume=?, ats=?, gaps=? WHERE id=(SELECT MAX(id) FROM queue)", made["resume"], made["ats"], made["gaps"])
    db.run("INSERT INTO forms VALUES((SELECT MAX(id) FROM queue WHERE kind='application'),'ready',?,'',0)", json.dumps([
        {"label": "First name", "type": "text", "required": True, "options": [], "answer": "Alex", "how": "profile"},
        {"label": "Do you need visa sponsorship?", "type": "combo", "required": True, "options": ["Yes", "No"], "answer": "", "how": "yours"},
        {"label": "Which offices suit you?", "type": "checkbox", "required": True, "options": ["Dubai", "Abu Dhabi"], "answer": "", "how": "yours"}]))
    for days, kind, title, stage in ((1, "founder", "Noor Example, Founder at Dune Works", ""), (2, "application", "Robotics intern at Barjeel Labs", ""), (4, "application", "Backend intern at Creek Cloud", "reply"), (6, "founder", "Omar Sample, CTO at Falcon Maps", "interview"), (9, "application", "Web intern at Tidepool", "rejected")):
        db.add_queue(kind, title, "Sent earlier.")
        q = db.one("SELECT MAX(id) FROM queue")[0]
        db.run("UPDATE queue SET status='sent', acted=? WHERE id=?", now - days * 86400, q)
        if stage:
            db.run("INSERT INTO outcomes VALUES(?,?,?)", q, stage, now)
    for i, name in enumerate(ctx.cfg["agents"]):
        db.run("INSERT INTO runs(agent,started,ended,ok,found,note) VALUES(?,?,?,?,?,'')", name, now - 200 * i, now - 190 * i, 1, i % 4)
