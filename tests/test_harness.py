import copy, datetime as dt, http.client, sqlite3, json, re, threading, time, urllib.parse
from types import SimpleNamespace as NS

import pytest, requests, yaml

from harness import begin, resume, supervisor
from harness.actions import act, outcome
from harness.agents import AGENTS, brief, find, forms, people, work
from harness.core import DB, LLM, ROOT, Ctx, Skip, Web, own, parse_json, url_key
from harness.dashboard import READS, Api, serve
from harness.mail import Mail, NotSent

CFG = yaml.safe_load((ROOT / "config.example.yaml").read_text())
CFG["search"].update(locations=["Dubai", "Abu Dhabi", "United Arab Emirates", "UAE"], country="United Arab Emirates", country_code="AE", season="May to August 2027",
                     founder_themes=["AI agents and automation", "health technology"])
PROFILE = yaml.safe_load((ROOT / "profile.example.yaml").read_text())


POST = "AI Intern. You must know Python, PyTorch and retrieval-augmented generation. Nice to have: Docker, Kubernetes. " * 3
SKILLS = {"required": ["Python", "PyTorch", "retrieval-augmented generation", "Rust"], "preferred": ["Docker", "Kubernetes"]}


class FakeClaude:
    """Returns queued answers and records every request."""
    def __init__(self, *answers):
        self.answers, self.calls, self.messages = list(answers), [], self

    def create(self, **kw):
        self.calls.append(copy.deepcopy(kw))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        stop, a = a if isinstance(a, tuple) else ("end_turn", a)
        return NS(content=[NS(type="text", text=a if isinstance(a, str) else json.dumps(a))], stop_reason=stop,
                  usage=NS(input_tokens=1000, output_tokens=100, server_tool_use=NS(web_search_requests=2)))


class FakeMail:
    def __init__(self, inbox=(), fail=None):
        self.inbox, self.fail, self.sent = list(inbox), fail, []

    def search(self, query, limit=25):
        return self.inbox

    def send(self, to, subject, body, resume="", reply_to=""):
        if self.fail:
            raise self.fail
        self.sent.append((to, subject, body))
        return f"<{len(self.sent)}@x>"

    def send_self(self, subject, body):
        self.sent.append(("me", subject, body))


@pytest.fixture
def make(tmp_path, monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GMAIL_ADDRESS", "me@example.com")
    monkeypatch.setattr("harness.core.shutil.which", lambda name: None)
    monkeypatch.setattr(work, "ROOT", tmp_path)
    monkeypatch.setattr(brief, "FOLDER", tmp_path / "briefs")
    monkeypatch.setattr(brief.sys, "platform", "test")

    def build(*answers, mail=None, key=True):
        cfg, db = copy.deepcopy(CFG), DB(tmp_path / f"{time.time_ns()}.db")
        ctx = Ctx(cfg, copy.deepcopy(PROFILE), db, llm=LLM(cfg, db, FakeClaude(*answers) if key else None), mail=mail or FakeMail(),
                  web=NS(page=lambda url: POST))
        return ctx
    return build


def founder(ctx, to="a@b.com", body="Hello", **kw):
    ctx.db.add_person("F " + to + body, "Co", "founder", contact=to)
    pid = ctx.db.one("SELECT MAX(id) i FROM people")["i"]
    ctx.db.add_queue("founder", "F at Co", body, person_id=pid, recipient=to, subject="Hi", **kw)
    return ctx.db.one("SELECT MAX(id) i FROM queue")["i"]


# --- finding

def test_same_job_with_tracking_links_is_saved_once(make):
    db = make().db
    assert db.add_job("AI Intern", "https://www.x.com/j/1/?utm_source=a", "X", "Dubai")
    assert not db.add_job("AI Intern (Dubai)", "https://x.com/j/1", "X", "Dubai")
    assert not db.add_job("AI Intern", "https://other.com/99", "X", "Dubai")
    assert not db.add_job("AI Intern", "javascript:alert(1)", "Y")
    assert url_key("https://ae.indeed.com/viewjob?jk=1&from=x") != url_key("https://ae.indeed.com/viewjob?jk=2")


def test_careers_keeps_only_uae_internships_and_learns_new_feeds(make):
    ctx = make()
    ctx.db.run("INSERT INTO feeds(kind,token) VALUES('greenhouse','careem')")
    job = lambda t, i, loc: {"title": t, "absolute_url": f"https://boards.greenhouse.io/careem/jobs/{i}", "location": {"name": loc}, "content": "&lt;p&gt;Build&lt;/p&gt;"}
    ctx.web = NS(json=lambda *a, **k: {"jobs": [job("AI Intern", 1, "Dubai, UAE"), job("Internal Auditor", 2, "Dubai"), job("AI Intern", 3, "Karachi")]})
    assert find.careers(ctx) == 1
    assert ctx.db.one("SELECT description d FROM jobs")["d"] == "Build"
    ctx.db.add_job("Intern", "https://jobs.lever.co/newco/abc", "NewCo", "Dubai")
    assert ctx.db.one("SELECT 1 FROM feeds WHERE kind='lever' AND token='newco'")


def test_network_trouble_does_not_drop_a_feed(make):
    ctx = make()
    ctx.db.run("INSERT INTO feeds(kind,token) VALUES('greenhouse','careem')")
    def down(*a, **k): raise requests.ConnectionError()
    ctx.web = NS(json=down)
    for _ in range(9):
        assert supervisor.run_once(ctx, "careers") == 0
    assert ctx.db.one("SELECT fails f FROM feeds")["f"] == 0


def test_alert_links_must_exist_in_the_email_and_mail_is_read_once(make):
    mail = FakeMail([{"id": "<1>", "from": "alerts@internshala.com", "subject": "New", "text": "AI Intern [https://internshala.com/i/1]"}])
    ctx = make({"jobs": [{"title": "AI Intern", "company": "A", "location": "Dubai", "url": "https://internshala.com/i/1"},
                         {"title": "Fake", "company": "B", "location": "Dubai", "url": "https://evil.com/x"}]}, mail=mail)
    assert find.boards(ctx) == 1
    assert find.boards(ctx) == 0
    assert len(ctx.llm.client.calls) == 1


def test_html_email_links_are_kept():
    m = Mail.parse(b"From: Jobs <J@Bayt.com>\r\nSubject: Hi\r\nContent-Type: text/html\r\n\r\n<style>x</style><a href='https://b.com/1?a=1&amp;b=2'>AI <b>Intern</b></a>")
    assert m["from"] == "j@bayt.com" and "AI Intern [https://b.com/1?a=1&b=2]" in m["text"]


# --- people

@pytest.mark.parametrize("url", ["https://www.linkedin.com/in/x", "https://linkedin.com", "https://lnkd.in/a"])
def test_no_agent_can_open_linkedin(url):
    with pytest.raises(PermissionError):
        Web().json("GET", url)


def test_email_without_a_source_page_is_dropped(make):
    ctx = make({"people": [{"name": "A B", "company": "C", "email": "a@c.com", "evidence": ""},
                           {"name": "D E", "company": "F", "email": "d@f.com", "evidence": "https://f.com/team"}]})
    assert people.founders(ctx) == 2
    assert [r["email"] for r in ctx.db.q("SELECT email FROM people ORDER BY id")] == ["", "d@f.com"]


# --- scoring and writing

def test_matcher_scores_and_filters(make):
    ctx = make({"scores": [{"id": 1, "score": 140, "why": "Good"}]})
    ctx.db.add_job("AI Intern", "https://x.com/1", "A", "Dubai")
    ctx.db.add_job("AI Intern", "https://x.com/2", "B", "London")
    assert work.matcher(ctx) == 2
    assert [r["score"] for r in ctx.db.q("SELECT score FROM jobs ORDER BY id")] == [100, 0]


def test_matcher_works_without_a_key(make):
    ctx = make(key=False)
    ctx.db.add_job("AI Engineering Intern", "https://x.com/1", "A", "Dubai")
    work.matcher(ctx)
    assert ctx.db.one("SELECT score FROM jobs")["score"] == 70


def test_writer_only_drafts_and_hides_unconfirmed_facts(make):
    ctx = make(SKILLS, {"cover_note": "Hi", "missing": ["visa"]}, {"note": "x" * 300}, {"note": "short"}, {"subject": "S", "body": "B"})
    ctx.db.add_job("AI Intern", "https://x.com/1", "A", "Dubai")
    ctx.db.run("UPDATE jobs SET score=90, status='scored'")
    ctx.db.add_person("R", "A", "recruiter"); ctx.db.add_person("F", "B", "founder")
    assert work.writer(ctx) == 3 and ctx.mail.sent == []
    assert {r["status"] for r in ctx.db.q("SELECT status FROM queue")} == {"pending"}
    assert ctx.db.one("SELECT body b FROM queue WHERE kind='linkedin'")["b"] == "short"
    assert not any("8.2" in json.dumps(c["messages"]) for c in ctx.llm.client.calls)


def test_writer_stops_when_your_queue_is_full(make):
    ctx = make()
    ctx.cfg["limits"]["max_pending_per_type"] = 1
    founder(ctx); ctx.db.add_person("New", "Co2", "founder")
    ctx.db.run("UPDATE people SET status='drafted' WHERE id=1")
    assert work.writer(ctx) == 0


def test_one_follow_up_then_silence(make):
    ctx = make({"body": "Just checking"})
    act(ctx, founder(ctx), "send", "a@b.com", "Hi", "Hello")
    assert work.writer(ctx) == 0
    ctx.db.run("UPDATE queue SET acted=acted-?", 7 * 86400)
    assert work.writer(ctx) == 1 and work.writer(ctx) == 0


def test_reply_cancels_follow_up_and_a_no_blocks_contact(make):
    ctx = make({"type": "declined", "body": ""}, mail=FakeMail([{"id": "<r>", "from": "a@b.com", "subject": "Re: Hi", "text": "No thanks"}]))
    qid = founder(ctx)
    act(ctx, qid, "send", "a@b.com", "Hi", "Hello")
    ctx.db.add_queue("followup", "f", "b", person_id=1, recipient="a@b.com")
    work.inbox(ctx)
    assert ctx.db.pending("followup") == 0
    assert "asked not to" in act(ctx, founder(ctx, body="2"), "send", "a@b.com", "Hi", "Again")


# --- sending

def test_sends_exactly_what_was_approved_once(make):
    ctx = make(); qid = founder(ctx)
    assert act(ctx, qid, "send", "a@b.com", "Edited", "New\r\ntext").startswith("Sent")
    assert "already" in act(ctx, qid, "send", "a@b.com", "Edited", "New text")
    assert ctx.mail.sent == [("a@b.com", "Edited", "New\ntext")]


def test_simultaneous_clicks_send_once(make):
    ctx = make(); qid = founder(ctx)
    ts = [threading.Thread(target=act, args=(ctx, qid, "send", "a@b.com", "Hi", "Hello")) for _ in range(12)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(ctx.mail.sent) == 1


@pytest.mark.parametrize("to,body", [("", "x"), ("nope", "x"), ("a@b.com", ""), ("a@b.com", "Meet on [date]")])
def test_incomplete_email_is_not_sent(make, to, body):
    ctx = make(); act(ctx, founder(ctx), "send", to, "Hi", body)
    assert ctx.mail.sent == [] and ctx.db.pending("founder") == 1


def test_no_second_cold_email_and_daily_cap(make):
    ctx = make(); ctx.cfg["limits"]["founder_emails_per_day"] = 2
    act(ctx, founder(ctx), "send", "a@b.com", "Hi", "x")
    assert "already emailed" in act(ctx, founder(ctx, body="2"), "send", "a@b.com", "Hi", "x")
    act(ctx, founder(ctx, "c@d.com"), "send", "c@d.com", "Hi", "x")
    assert "Daily limit" in act(ctx, founder(ctx, "e@f.com"), "send", "e@f.com", "Hi", "x")
    assert len(ctx.mail.sent) == 2


def test_failed_login_can_retry_but_a_dropped_send_cannot(make):
    ctx = make(mail=FakeMail(fail=NotSent("login"))); act(ctx, founder(ctx), "send", "a@b.com", "Hi", "x")
    assert ctx.db.pending("founder") == 1
    ctx = make(mail=FakeMail(fail=TimeoutError())); act(ctx, founder(ctx), "send", "a@b.com", "Hi", "x")
    assert ctx.db.one("SELECT status s FROM queue")["s"] == "uncertain"


# --- running

def test_budget_stops_ai_and_paused_turns_continue(make):
    ctx = make(("pause_turn", "Searching. "), {"ok": 1})
    assert ctx.llm.ask("q") == {"ok": 1} and len(ctx.llm.client.calls[1]["messages"]) == 2
    ctx.db.run("UPDATE spend SET usd=99")
    with pytest.raises(Skip):
        ctx.llm.ask("q")


def test_parse_json_ignores_chatter():
    assert parse_json('I looked [1]. ```json\n{"a": [1]}\n``` Done') == {"a": [1]}
    with pytest.raises(ValueError):
        parse_json("none")


def test_a_crash_is_recorded_and_every_agent_survives_no_setup(make):
    ctx = make(RuntimeError("boom"))
    assert supervisor.run_once(ctx, "webscout") == 0
    assert "boom" in ctx.db.one("SELECT note n FROM runs")["n"]
    ctx = make(key=False)
    assert all(supervisor.run_once(ctx, n) in (1, 2) for n in AGENTS)


def test_agents_run_again_and_again(make, monkeypatch):
    ctx, hits = make(key=False), []
    monkeypatch.setitem(AGENTS, "matcher", (lambda c: hits.append(1), ""))
    ctx.cfg["agents"] = {"matcher": {"every": 0.0005}}
    stop = threading.Event()
    threading.Thread(target=supervisor.loop, args=(ctx, "matcher", stop, 0), daemon=True).start()
    time.sleep(0.6); stop.set()
    assert len(hits) >= 3


# --- dashboard

def test_dashboard_blocks_forged_requests_and_sends_once(make):
    ctx = make(); qid = founder(ctx, body="<script>alert(1)</script>")
    s = serve(ctx, port=0, bind="127.0.0.1"); threading.Thread(target=s.serve_forever, daemon=True).start()
    port = s.server_address[1]

    def call(method, path, body=None, host="localhost", token=""):
        c = http.client.HTTPConnection("127.0.0.1", port)
        c.request(method, path, json.dumps(body or {}), {"Host": f"{host}:{port}", "X-Token": token, "Content-Type": "application/json"})
        r = c.getresponse(); return r.status, r.read(), dict(r.getheaders())
    for name in READS:
        code, raw, head = call("GET", f"/api/{name}")
        assert code == 200 and head["Content-Type"] == "application/json" and json.loads(raw) is not None, name
    assert call("GET", "/api/_secret")[0] == 404 and call("GET", "/resume?id=1")[0] == 404
    assert call("GET", "/api/queue", host="evil.com")[0] == 403 and call("GET", "/api/session", host="evil.com")[0] == 403
    assert "resume_pdf" not in call("GET", "/../../profile.yaml")[1].decode()          # never a file outside the web app
    form = {"do": "send", "id": qid, "recipient": "a@b.com", "subject": "Hi", "body": "Hello"}
    assert call("POST", "/api/do", form, token="wrong")[0] == 403 and ctx.mail.sent == []
    token = json.loads(call("GET", "/api/session")[1])["token"]
    assert call("POST", "/api/do", form, host="evil.com", token=token)[0] == 403
    assert json.loads(call("POST", "/api/do", form, token=token)[1])["ok"] and not json.loads(call("POST", "/api/do", form, token=token)[1])["ok"]
    assert len(ctx.mail.sent) == 1
    s.shutdown()


def test_dashboard_actions(make):
    ctx = make(); api = Api(ctx); q = founder(ctx)
    assert api.do({"do": "reject", "id": q})[0] and api.do({"do": "restore", "id": q})[0] and ctx.db.pending("founder") == 1
    act(ctx, q, "send", "a@b.com", "Hi", "Hello")
    assert not api.do({"do": "restore", "id": q})[0]                      # something sent can never go back in the queue
    api.do({"do": "stage", "id": q, "stage": "offer"}); assert api.pipeline(0)[0]["stage"] == "offer"
    api.do({"do": "stage", "id": q, "stage": "sent"}); assert api.pipeline(0)[0]["stage"] == "sent" and not ctx.db.q("SELECT * FROM outcomes")
    assert not api.do({"do": "stage", "id": q, "stage": "x"})[0]
    assert api.do({"do": "set", "key": "limits.daily_budget_usd", "value": "5"})[0] and ctx.cfg["limits"]["daily_budget_usd"] == 5
    for key, v in (("limits.founder_emails_per_day", 50), ("limits.nope", 1), ("every.nope", 10), ("models.fast", 1), ("limits.min_score", "x"), ("limits.min_score", "nan")):
        assert not api.do({"do": "set", "key": key, "value": v})[0], key
    assert api.do({"do": "addjob", "url": "https://x.com/9", "title": "Role"})[0] and not api.do({"do": "addjob", "url": "javascript:1", "title": "Role"})[0]
    assert ctx.db.one("SELECT wanted w, status s FROM jobs")["w"] == 1


# --- open or closed, forms, live status

def test_closed_jobs_leave_the_queue_and_blocked_sites_stay_unknown(make):
    ctx = make()
    pages = {"gone": requests.HTTPError(response=NS(status_code=404)), "blocked": requests.HTTPError(response=NS(status_code=403)),
             "filled": ("u", "This position has been filled. " + "x " * 400), "up": ("u", "<p>" + "Great role. " * 60)}

    def source(url):
        r = pages[url.rsplit("/", 1)[1]]
        if isinstance(r, Exception): raise r
        return r
    ctx.web = NS(source=source)
    for k in pages:
        ctx.db.add_job("AI Intern " + k, "https://x.com/" + k, "A", "Dubai")
    ctx.db.run("UPDATE jobs SET status='drafted', score=90")
    for j in ctx.db.q("SELECT id FROM jobs"):
        ctx.db.add_queue("application", "t", "b", job_id=j["id"])
    assert find.checker(ctx) == 2
    assert {j["title"].split()[-1]: j["live"] for j in ctx.db.q("SELECT * FROM jobs")} == {"gone": "closed", "blocked": "unknown", "filled": "closed", "up": "open"}
    assert ctx.db.pending("application") == 2 and find.checker(ctx) == 0          # not checked again so soon


def test_a_job_missing_from_the_company_feed_is_closed_but_an_empty_feed_is_not_trusted(make):
    ctx = make(); feed = {"kind": "greenhouse", "token": "acme"}
    ctx.db.add_job("AI Intern", "https://job-boards.eu.greenhouse.io/acme/jobs/1", "acme", "Dubai")
    ctx.db.add_job("AI Intern", "https://job-boards.greenhouse.io/other/jobs/1", "other", "Dubai")
    find.compare(ctx, feed, set()); assert not ctx.db.q("SELECT * FROM jobs WHERE status='closed'")
    find.compare(ctx, feed, {"job-boards.eu.greenhouse.io/acme/jobs/2"})
    assert [j["company"] for j in ctx.db.q("SELECT * FROM jobs WHERE status='closed'")] == ["acme"]


def test_personal_and_legal_questions_are_never_answered_for_you(make):
    ctx = make({"answers": [{"n": 1, "answer": "June"}, {"n": 2, "answer": "Mars"}, {"n": 3, "answer": "Yes"}, {"n": 99, "answer": "x"}]})
    ctx.db.add_job("AI Intern", "https://jobs.lever.co/a/1", "A", "Dubai"); ctx.db.add_queue("application", "t", "note", job_id=1)
    f = lambda label, options=(), kind="text": {"label": label, "type": kind, "required": True, "options": list(options), "at": [0]}
    out = forms.answers(ctx, ctx.db.one("SELECT * FROM queue"), ctx.db.one("SELECT * FROM jobs"),
                        [f("First Name"), f("Start month", ["June", "July"], "combo"), f("Which planet", ["Earth"], "combo"), f("Do you require visa sponsorship?", ["Yes", "No"], "combo"),
                         f("Gender", ["Male", "Female"], "combo"), f("Expected salary"), f("Current GPA")])
    assert [x["answer"] for x in out] == ["Alex", "June", "", "", "", "", ""]
    asked = ctx.llm.client.calls[0]["messages"][0]["content"]
    assert "sponsorship?" not in asked and "Gender" not in asked
    forms.save(ctx, 1, "ready", out)
    forms.keep(ctx, 1, {"a2": "Earth", "a3": "Yes"})
    assert [r["question"] for r in ctx.db.q("SELECT * FROM answers")] == ["which planet"]     # the visa answer is not reused elsewhere


FORM = """<form onsubmit="document.body.innerHTML='SUBMITTED'"><label for=a>First Name *</label><input id=a required><label for=e>Email</label><input id=e type=email>
<label for=v>Do you require visa sponsorship?*</label><select id=v required><option>Select...</option><option>Yes</option><option>No</option></select>
<fieldset><legend>Office *</legend><label><input type=checkbox name=o value=1>Dubai</label><label><input type=checkbox name=o value=2>London</label></fieldset>
<input type=file id=resume><button>Submit application</button></form>"""


def test_form_is_filled_from_saved_answers_and_never_submitted(tmp_path):
    sync = pytest.importorskip("playwright.sync_api").sync_playwright
    page_file, pdf = tmp_path / "f.html", tmp_path / "r.pdf"; page_file.write_text(FORM); pdf.write_bytes(b"%PDF-1.4")
    with sync() as p:
        try: b = forms.browser(p, False)
        except Skip: pytest.skip("Chrome is not installed")
        page = b.new_page(); fields = forms.read(page, page_file.as_uri())
        assert [(f["label"], f["type"], f["required"]) for f in fields] == [("First Name", "text", True), ("Email", "text", False), ("Do you require visa sponsorship?", "select", True), ("Office", "checkbox", True), ("Resume", "file", False)]
        for f, a in zip(fields, ("Alex", "me@example.com", "", "Dubai; London", "resume")): f["answer"] = a
        done, left = forms.enter(page, page_file.as_uri(), fields, pdf)
        assert done == 4 and left == ["Do you require visa sponsorship?"]
        assert page.input_value("#a") == "Alex" and page.locator("input[name=o]:checked").count() == 2 and page.input_value("#v") == "Select..."
        assert page.evaluate("document.querySelector('#resume').files[0].name") == "r.pdf" and "SUBMITTED" not in page.inner_text("body")
        b.close()


def test_searching_agents_leave_budget_for_applications_and_pause_works(make, monkeypatch):
    ctx = make({"jobs": []}); ctx.llm._spend(ctx.cfg["limits"]["daily_budget_usd"] * 0.8, 0)
    assert supervisor.run_once(ctx, "webscout") == 2 and "kept for scoring" in ctx.db.one("SELECT note n FROM runs")["n"]
    ctx.llm.ready()                                                        # others may still work
    ctx.live["matcher"] = {"running": True}; assert supervisor.run_once(ctx, "matcher") == 2      # no second copy
    hits = []; monkeypatch.setitem(AGENTS, "brief", (lambda c: hits.append(1), ""))
    ctx.cfg["agents"] = {"brief": {"every": 0.0005, "paused": True}}; stop = threading.Event()
    threading.Thread(target=supervisor.loop, args=(ctx, "brief", stop, 0), daemon=True).start()
    time.sleep(0.2); stop.set(); assert hits == []


# --- resume and ATS

MASTER = yaml.safe_load((ROOT / "resume.example.yaml").read_text())





def test_evidence_points_at_the_line_that_proves_each_skill():
    got = resume.evidence(MASTER, {"required": ["PyTorch", "agentic AI", "Kubernetes"], "preferred": ["React", "PyTorch model"]})
    line = {a["text"]: a["line"] is not None and got["lines"][a["line"]] for a in got["asks"]}
    assert line["PyTorch"]["where"].startswith("Rehab Tracker") and "PyTorch" in line["PyTorch"]["text"]      # a project beats the skills list
    assert "AI agents" in line["agentic AI"]["text"]      # the same skill under another name
    assert line["Kubernetes"] is False                    # hidden in extra_skills, so never claimed
    assert line["React"]["where"] == "Skills" and [a["required"] for a in got["asks"]] == [True, True, True, False, False]
    assert len({l["text"] for l in got["lines"]}) == len(got["lines"])


def test_a_fresh_copy_runs_on_the_example_files(tmp_path, monkeypatch):
    monkeypatch.setattr("harness.core.ROOT", tmp_path)
    assert own("resume.yaml").name == "resume.example.yaml"
    (tmp_path / "resume.yaml").write_text("name: Me")
    assert own("resume.yaml").name == "resume.yaml"


def test_resume_is_one_page_readable_and_adds_no_claims(tmp_path, monkeypatch):
    monkeypatch.setenv("GMAIL_ADDRESS", "me@example.com")
    kw = resume.real_keywords(SKILLS, POST)
    assert "Rust" not in kw["required"]                       # not in the post, so ignored
    pdf = resume.render(resume.tailor(MASTER, kw), tmp_path / "r.pdf")
    ats, missing, problems = resume.score(pdf, kw)
    assert missing == ["Kubernetes"] and problems == []
    assert ats == int(80 * 7 / 8 + 20)                        # three required (x2) and Docker, out of 8
    text = resume.words(" ".join(p.extract_text() for p in resume.PdfReader(str(pdf)).pages))
    assert "kubernete" not in text and "retrieval augmented generation" in text   # the post's wording for RAG
    for x in MASTER["experience"] + MASTER["projects"]:
        assert all(resume.words(b).strip() in text for b in x["bullets"])


def test_ats_score_counts_real_gaps_and_refuses_thin_posts(tmp_path, monkeypatch):
    monkeypatch.setenv("GMAIL_ADDRESS", "me@example.com")
    pdf = resume.render(MASTER, tmp_path / "r.pdf")
    assert resume.score(pdf, {"required": ["Java", "Go", "AWS", "Rust"], "preferred": []})[0] == 20
    assert resume.score(pdf, {"required": ["Python"], "preferred": []})[0] is None
    assert not resume.has(resume.words("JavaScript, C++"), "Java") and not resume.has(resume.words("C++"), "C")
    unsure = {**MASTER, "extra_skills": [{"ok": False, "row": "Languages", "text": "AWS"}]}      # whatever you have confirmed since
    assert resume.hint(unsure, ["AWS", "Java"]) == ["AWS"]


def test_low_ats_is_shown_not_held_and_closed_posts_are_dropped(make):
    ctx = make({"required": ["Python", "Kubernetes", "Docker", "PyTorch"], "preferred": []}, {"cover_note": "Hi", "missing": []})
    ctx.db.add_job("AI Intern", "https://x.com/1", "A", "Dubai"); ctx.db.run("UPDATE jobs SET score=90, status='scored'")
    work.writer(ctx)
    q = ctx.db.one("SELECT * FROM queue")
    assert q["ats"] == 80 and "Kubernetes" in q["gaps"]
    assert Api(ctx).queue(0)[0]["ats"] == 80                      # shown as advice, not a gate
    ctx.resume["extra_skills"].append({"ok": True, "row": "Languages", "text": "Kubernetes"})   # you confirm it
    assert resume.rebuild(ctx) == 1 and ctx.db.one("SELECT ats a FROM queue")["a"] == 100

    def gone(url): raise requests.HTTPError(response=NS(status_code=404))
    ctx = make(); ctx.web = NS(page=gone)
    ctx.db.add_job("AI Intern", "https://x.com/1", "A", "Dubai"); ctx.db.run("UPDATE jobs SET score=90, status='scored'")
    assert work.writer(ctx) == 0 and ctx.db.one("SELECT status s FROM jobs")["s"] == "closed"


# --- brief, Claude Code route and web safety

def test_brief_is_sent_once_and_only_to_me(make):
    ctx = make(key=False); ctx.cfg["brief_hour"], ctx.cfg["morning_hour"] = 0, 99
    founder(ctx); supervisor.run_once(ctx, "matcher")
    assert brief.brief(ctx) == 1 and brief.brief(ctx) == 0
    (to, _, body), = ctx.mail.sent
    assert to == "me" and "Nothing was submitted or sent today" in body and "1 emails" in body


def test_claude_code_route_has_no_tools_when_reading(make, monkeypatch):
    ctx, calls = make(key=False), []
    monkeypatch.setattr("harness.core.shutil.which", lambda name: "/bin/claude")
    out = {"is_error": False, "result": '{"ok":1}', "total_cost_usd": 0.5, "modelUsage": {"m": {"webSearchRequests": 2}}}
    monkeypatch.setattr("harness.core.subprocess.run", lambda cmd, **k: calls.append((cmd, k)) or NS(stdout=json.dumps(out), stderr=""))
    assert ctx.llm.ask("untrusted") == {"ok": 1}
    cmd = calls[0][0]
    assert cmd[cmd.index("--tools") + 1] == "" and "untrusted" not in cmd and "--allowedTools" not in cmd
    assert ctx.llm.spent() == 0.5
    out["is_error"] = True
    with pytest.raises(RuntimeError):
        ctx.llm.ask("x")
    ctx.db.run("UPDATE spend SET usd=99")
    with pytest.raises(Skip):
        ctx.llm.ask("x")


@pytest.mark.parametrize("url", ["http://127.0.0.1:8080/", "http://localhost/", "http://192.168.1.1/", "file:///etc/passwd", "https://www.linkedin.com/jobs/1"])
def test_page_reader_refuses_private_and_linkedin_addresses(url):
    with pytest.raises(PermissionError):
        Web().page(url)


def test_workable_and_smartrecruiters_feeds(make):
    web = NS(json=lambda m, url: {"jobs": [{"title": "AI Intern", "url": "u", "city": "Dubai", "country": "UAE", "description": "<p>x</p>"}]} if "workable" in url
             else {"content": [{"id": "7", "name": "Data Intern", "location": {"city": "Dubai"}}]})
    assert list(find.read_feed(web, "workable", "a")) == [("AI Intern", "u", "Dubai, UAE", "x")]
    assert list(find.read_feed(web, "smartrecruiters", "B"))[0][1] == "https://jobs.smartrecruiters.com/B/7"
    db = make().db; db.add_job("Intern", "https://apply.workable.com/acme/jobs/view/1", "Acme", "Dubai")
    assert db.one("SELECT 1 FROM feeds WHERE kind='workable' AND token='acme'")


def test_pasted_post_builds_and_scores_the_resume(make):
    ctx = make({"required": [], "preferred": []}, {"cover_note": "Hi"}, {"required": ["Python", "PyTorch"], "preferred": ["Docker", "retrieval-augmented generation"]})
    def refused(url): raise requests.HTTPError(response=NS(status_code=403))
    ctx.web = NS(page=refused)
    ctx.db.add_job("AI Intern", "https://x.com/1", "A", "Dubai"); ctx.db.run("UPDATE jobs SET score=90, status='scored'")
    assert work.writer(ctx) == 1 and ctx.db.one("SELECT ats a FROM queue")["a"] is None
    assert "Paste" in work.rescore(ctx, 1, "short")
    assert work.rescore(ctx, 1, POST).endswith("100/100.")


def test_joined_skills_are_counted_separately():
    kw = resume.real_keywords({"required": ["TypeScript/JavaScript", "CI/CD"]}, "TypeScript/JavaScript and CI/CD")
    assert kw["required"] == ["TypeScript", "JavaScript", "CI/CD"]


# --- morning list, weekly review, results, backup, live settings, Workday

def at(monkeypatch, *when):
    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(*when)
    monkeypatch.setattr(brief, "datetime", Clock)
    return Clock(*when)


def test_morning_list_is_the_top_five_and_arrives_once(make, monkeypatch):
    ctx = make(key=False)
    for i in range(6):
        founder(ctx, to=f"a{i}@b.com")
    ctx.db.add_queue("reply", "x@y.com replied", "Hi", recipient="x@y.com")
    at(monkeypatch, 2027, 1, 4, 6, 50)
    assert brief.brief(ctx) == 0
    at(monkeypatch, 2027, 1, 4, 7, 5)
    assert brief.brief(ctx) == 1 and brief.brief(ctx) == 0
    (to, title, body), = ctx.mail.sent
    assert to == "me" and "1. Answer: x@y.com" in body and "5. " in body and "6. " not in body and "7 items" in body


def test_a_brief_gmail_refused_is_tried_again(make, monkeypatch):
    ctx = make(key=False)
    at(monkeypatch, 2027, 1, 4, 7, 5)
    good, ctx.mail.send_self = ctx.mail.send_self, lambda *a: (_ for _ in ()).throw(NotSent("offline"))
    with pytest.raises(NotSent):
        brief.brief(ctx)
    ctx.mail.send_self = good
    assert brief.brief(ctx) == 1 and len(ctx.mail.sent) == 1


def test_sunday_review_counts_results_and_flags_a_weak_email(make, monkeypatch):
    ctx = make(key=False)
    now = at(monkeypatch, 2027, 1, 3, 18, 10)                      # a Sunday
    two_days_ago = now.timestamp() - 2 * 86400
    for i in range(40):
        founder(ctx, to=f"a{i}@b.com", status="sent", acted=two_days_ago)
    ctx.db.run("INSERT INTO runs(agent,started) VALUES('careers',?)", two_days_ago)
    ctx.db.run("INSERT INTO outcomes VALUES(1,'interview',?)", two_days_ago)
    for s in (0, 60, 240, 4000, 4060):
        ctx.db.run("INSERT INTO visits VALUES(?)", two_days_ago + s)
    assert brief.brief(ctx) == 1 and brief.brief(ctx) == 0
    body = ctx.mail.sent[0][2]
    for line in ("Founder emails sent: 40 (0)", "Interviews: 1 (0)", "Minutes on the dashboard: 5 (0)", "0%, 0 of 40", "Rewrite the founder email"):
        assert line in body
    at(monkeypatch, 2027, 1, 9, 18, 10)
    assert brief.review(ctx, dt.datetime(2027, 1, 10, 18)).count("Founder emails sent: 0 (40)") == 1


def test_results_can_be_recorded_and_undone_only_for_sent_items(make):
    ctx = make(key=False)
    waiting, sent = founder(ctx), founder(ctx, to="c@d.com", status="sent")
    assert outcome(ctx, waiting, "offer") == "Unknown action." and outcome(ctx, sent, "nonsense") == "Unknown action."
    assert outcome(ctx, sent, "offer") == "Offer recorded." and ctx.db.one("SELECT 1 FROM outcomes")
    assert outcome(ctx, sent, "offer") == "Offer removed." and not ctx.db.one("SELECT 1 FROM outcomes")


def test_backup_is_daily_restorable_and_pruned(make, tmp_path):
    ctx, folder = make(key=False), tmp_path / "backups"
    founder(ctx)
    folder.mkdir()
    for d in range(10, 30):
        (folder / f"harness-2026-11-{d}.db").write_text("old")
    assert ctx.db.backup(folder) and not ctx.db.backup(folder)
    kept = sorted(folder.glob("*"))
    assert len(kept) == 14 and sqlite3.connect(kept[-1]).execute("SELECT COUNT(*) FROM queue").fetchone()[0] == 1


def test_edited_settings_load_without_a_restart_and_a_typo_is_ignored(tmp_path, monkeypatch):
    for f in Ctx.FILES:
        (tmp_path / f).write_text(own(f).read_text())
    monkeypatch.setattr("harness.core.ROOT", tmp_path)
    ctx = Ctx.load(tmp_path / "x.db")
    def edit(text):
        ctx.edited = [0]
        (tmp_path / "config.yaml").write_text(text)
        ctx.refresh()
    edit((ROOT / "config.example.yaml").read_text().replace("min_score: 65", "min_score: 71"))
    assert ctx.cfg["limits"]["min_score"] == ctx.llm.cfg["limits"]["min_score"] == 71
    edit("limits: [broken")
    assert ctx.cfg["limits"]["min_score"] == 71


def test_workday_feed_reads_details_only_for_internships(make):
    calls = []
    def fake(method, url, **kw):
        calls.append(method)
        if method == "GET":
            return {"jobPostingInfo": {"jobDescription": "<p>Python</p>"}}
        return {"jobPostings": [{"title": "AI Intern", "locationsText": "2 Locations", "externalPath": "/job/Dubai-United-Arab-Emirates/AI-Intern_R1"},
                                {"title": "Director", "locationsText": "Dubai", "externalPath": "/job/Dubai/Director_R2"}, {"title": "Odd"}]}
    ctx = make(key=False); ctx.web = NS(json=fake)
    ctx.db.add_job("Old", "https://acme.wd3.myworkdayjobs.com/en-US/Careers/job/Dubai/Old_R9")
    assert ctx.db.one("SELECT token FROM feeds WHERE kind='workday'")["token"] == "acme.wd3.myworkdayjobs.com/Careers"
    assert find.careers(ctx) == 1 and calls.count("GET") == 1
    n = len(calls); find.careers(ctx)
    assert len(calls) == n                      # not asked again within 3 hours
    j = ctx.db.one("SELECT * FROM jobs WHERE title='AI Intern'")
    assert j["description"] == "Python" and j["url"] == "https://acme.wd3.myworkdayjobs.com/Careers/job/Dubai-United-Arab-Emirates/AI-Intern_R1"


def test_resume_is_found_after_the_project_moves(monkeypatch, tmp_path):
    monkeypatch.setattr(resume, "ROOT", tmp_path)
    new = tmp_path / "data" / "resumes" / "7" / "cv.pdf"
    new.parent.mkdir(parents=True); new.write_text("x")
    assert resume.locate("/old/mac/data/resumes/7/cv.pdf") == new


def test_a_busy_feed_is_not_dropped(make):
    ctx = make(key=False)
    ctx.db.run("INSERT INTO feeds(kind,token) VALUES('lever','x')")
    def busy(*a, **k):
        raise requests.HTTPError(response=NS(status_code=429))
    ctx.web = NS(json=busy)
    with pytest.raises(RuntimeError):
        find.careers(ctx)
    assert ctx.db.one("SELECT fails FROM feeds")["fails"] == 0


def test_one_posting_under_two_languages_is_one_job():
    u = "36855ffa-f704-40be-bf77-a8b4deb360fa"
    assert url_key(f"https://www.r.com/en-US/careers/position/data-scientist-{u}/") == url_key(f"https://r.com/careers/position/{u}")


def test_only_a_published_company_address_is_used_and_others_move_to_linkedin(make):
    site = {"https://good.ae/": '<h1>Good Robotics</h1><a href="/contact-us">x</a> privacy@good.ae stranger@else.com',
            "https://good.ae/contact-us": '<a href="mailto:hello@good.ae">write</a>',
            "https://wrong.com/": "Another firm entirely, info@wrong.com"}
    lookup = {"companies": [{"id": 2, "website": "https://wrong.com/"}]}
    ctx = make({"companies": [{"id": 1, "website": "https://good.ae/"}, {"id": 2, "website": "https://wrong.com/"}]}, lookup, lookup)
    def source(url):
        if url not in site:
            raise requests.HTTPError()
        return url, site[url]
    ctx.web = NS(source=source)
    for name, co in (("Sara K", "Good Robotics (Dubai)"), ("Omar B", "Zephyr")):
        ctx.db.add_person(name, co, "founder")
        ctx.db.add_queue("founder", name, "Hello", person_id=ctx.db.one("SELECT MAX(id) i FROM people")["i"], error=people.NO_EMAIL + " Check: x")
    assert people.contacts(ctx) == 1
    assert ctx.db.one("SELECT status FROM queue WHERE id=2")["status"] == "pending"      # not given up on yet
    assert people.contacts(ctx) == people.contacts(ctx) == people.contacts(ctx) == 0     # third try gives up, then nothing is due
    a, b = ctx.db.q("SELECT * FROM queue ORDER BY id")
    assert a["recipient"] == "hello@good.ae" and a["status"] == "pending" and people.NO_EMAIL not in a["error"] and "good.ae/contact-us" in a["error"]
    assert b["status"] == "rejected" and ctx.db.one("SELECT kind, status FROM people WHERE id=2")["kind"] == "recruiter"
    assert ctx.mail.sent == []


# --- making it yours

ANSWERS = {"name": "Mina Köhler", "study": "a master's student graduating in 2027", "country": "Germany", "code": "de", "cities": "Berlin, Munich", "zone": "Europe/Berlin",
           "roles": "product design intern, UX research intern", "remote": "no", "season": "March to August 2027", "home_city": "Kiel: north"}


def answer(text):
    key = next(k for k, q, *_ in begin.QUESTIONS if text.startswith(q))
    return ANSWERS.get(key, "")


def test_first_run_writes_settings_for_another_country_and_keeps_existing_files(tmp_path, monkeypatch):
    monkeypatch.setattr("harness.core.ROOT", tmp_path)
    (tmp_path / "config.example.yaml").write_text((ROOT / "config.example.yaml").read_text())
    begin.new(answer)
    text = (tmp_path / "config.yaml").read_text()
    s, p = yaml.safe_load(text)["search"], yaml.safe_load((tmp_path / "profile.yaml").read_text())
    assert s["locations"] == ["Berlin", "Munich", "Germany"] and s["country_code"] == "DE" and s["allow_remote"] is False and s["timezone"] == "Europe/Berlin"
    assert "design" in s["title_words"] and "intern" not in s["title_words"] and "# where web searches" in text
    assert "Kingdom" not in text and "London" not in text and set(yaml.safe_load(text)) == set(CFG)
    assert p["name"] == "Mina Köhler" and p["form"]["city"] == "Kiel: north" and (tmp_path / "profile.yaml").stat().st_mode & 0o077 == 0
    begin.new(lambda q: pytest.fail("asked again"))
    assert (tmp_path / "config.yaml").read_text() == text


def test_searches_follow_the_country_in_settings(make):
    ctx = make({"people": []}, {"people": []}, {"jobs": []})
    ctx.cfg["search"].update(country="Germany", country_code="DE", city="Berlin", timezone="Europe/Berlin", founder_places="Berlin or Munich", locations=["Berlin"], candidate="a master's student")
    people.linkedin(ctx); people.founders(ctx); find.webscout(ctx)
    calls = ctx.llm.client.calls
    sent = " ".join(c["messages"][0]["content"] for c in calls)
    assert "in Germany" in sent and "Berlin or Munich" in sent and "a master's student" in sent and "Emirates" not in sent and "Dubai" not in sent
    assert calls[0]["tools"][0]["user_location"]["country"] == "DE"
    asked = []
    list(find.read_feed(NS(json=lambda m, url, **k: asked.append(url) or {"content": []}), "smartrecruiters", "B", "Germany", "DE"))
    assert "country=de&" in asked[0]


def test_resume_import_keeps_the_shape_and_points_out_new_words(make, tmp_path, monkeypatch, capsys):
    pdf = resume.render(yaml.safe_load((ROOT / "resume.example.yaml").read_text()), tmp_path / "cv.pdf")
    monkeypatch.setattr("harness.core.ROOT", tmp_path)
    (tmp_path / "resume.example.yaml").write_text((ROOT / "resume.example.yaml").read_text())
    ctx = make({"name": "ALEX EXAMPLE", "headline": ["Software Engineer"], "skills": {"Languages": ["Python"]}, "experience": [{"left": "Astronaut | Moonbase", "bullets": None}], "projects": "odd"})
    begin.read_resume(ctx, pdf)
    made = yaml.safe_load((tmp_path / "resume.yaml").read_text())
    assert made["projects"] == [] and made["experience"][0]["bullets"] == [] and "Moonbase" in capsys.readouterr().out
    assert resume.build(made, {"required": ["Python"], "preferred": []}, tmp_path / "out.pdf")["resume"] and (tmp_path / "resume" / "Resume.pdf").exists()
    with pytest.raises(SystemExit):
        begin.read_resume(ctx, pdf)
