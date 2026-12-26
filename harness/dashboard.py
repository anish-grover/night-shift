"""The dashboard server: a small JSON API and the built web app in web/dist.
Reachable only from this computer."""
import json, os, secrets, threading, time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .actions import OUTCOMES, act
from .agents import AGENTS, forms
from .agents.brief import FOLDER, TEAMS, compose, review
from .agents.work import rescore
from .core import ROOT
from .resume import evidence, locate
from .supervisor import run_once

DIST = ROOT / "web" / "dist"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".json": "application/json"}
CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"


class Api:
    """What the web app can read and do. Every change goes through `do`."""
    def __init__(self, ctx, sample=False):
        self.ctx, self.db, self.sample = ctx, ctx.db, sample

    def rows(self, sql, *a):
        return [dict(r) for r in self.db.q(sql, *a)]

    # --- reading

    def live(self, _):
        """Polled every few seconds, so it stays small."""
        team, day = {n: t for t, names in TEAMS.items() for n in names}, time.time() - 86400
        use = {r["agent"]: r for r in self.db.q("SELECT * FROM usage WHERE day=?", time.strftime("%Y-%m-%d"))}
        last = {r["agent"]: r for r in self.db.q("SELECT * FROM runs WHERE id IN(SELECT MAX(id) FROM runs GROUP BY agent)")}
        today = {r["agent"]: r for r in self.db.q("SELECT agent, COUNT(*) n, SUM(found) f, SUM(ok=0) bad FROM runs WHERE started>? GROUP BY agent", day)}
        agents = []
        for name, (_, what) in AGENTS.items():
            x, r, t, u = self.ctx.live.get(name, {}), last.get(name), today.get(name), use.get(name)
            conf = self.ctx.cfg["agents"].get(name, {})
            agents.append({"name": name, "team": team.get(name, "Brief"), "what": what, "running": bool(x.get("running")), "doing": x.get("doing", ""),
                           "since": x.get("since"), "next": x.get("next"), "every": conf.get("every"), "paused": bool(conf.get("paused")),
                           "last": r and r["ended"], "ok": r and r["ok"], "note": r["note"] if r else "",
                           "runs": t["n"] if t else 0, "found": (t["f"] or 0) if t else 0, "errors": (t["bad"] or 0) if t else 0,
                           "calls": u["calls"] if u else 0, "usd": u["usd"] if u else 0})
        waiting = {r["kind"]: r["n"] for r in self.db.q("SELECT kind, COUNT(*) n FROM queue WHERE status='pending' GROUP BY kind")}
        return {"agents": agents, "waiting": waiting, "spent": self.ctx.llm.spent(), "budget": self.ctx.cfg["limits"]["daily_budget_usd"], "sample": self.sample,
                "now": time.time(), "activity": self.rows("SELECT id, agent, ended, ok, found, note FROM runs WHERE ok=0 OR found>0 ORDER BY id DESC LIMIT 30")}

    def queue(self, _):
        out = self.rows("""SELECT q.id, q.kind, q.title, q.recipient, q.subject, q.body, q.link, q.score, q.error, q.created, q.ats, q.gaps, q.resume, q.status,
            j.location, j.why, j.live, j.checked, j.company, f.state form_state, f.fields, f.note form_note,
            p.note person_note, p.role person_role, p.evidence person_source
            FROM queue q LEFT JOIN jobs j ON j.id=q.job_id LEFT JOIN forms f ON f.queue_id=q.id LEFT JOIN people p ON p.id=q.person_id WHERE q.status IN('pending','uncertain','sending')
            ORDER BY CASE q.kind WHEN 'reply' THEN 0 WHEN 'application' THEN 1 WHEN 'founder' THEN 2 WHEN 'followup' THEN 3 ELSE 4 END, q.score DESC, q.created""")
        for q in out:
            q["fields"] = json.loads(q["fields"] or "[]")
            q["window"] = q["id"] in forms.OPEN
            saved = locate(q["resume"]).with_name("keywords.json") if q["resume"] else None
            q["has_resume"], q["match"] = bool(q.pop("resume")), {"asks": [], "lines": []}
            if saved and saved.is_file():
                q["match"] = evidence(self.ctx.resume, json.loads(saved.read_text()))
        return out

    def jobs(self, _):
        return self.rows("SELECT id,title,company,location,url,source,substr(description,1,3000) description,found,score,why,status,live,checked,wanted FROM jobs WHERE status<>'duplicate' ORDER BY found DESC LIMIT 1000")

    def people(self, _):
        return self.rows("SELECT id,name,role,company,kind,url,email,evidence,note,found,status FROM people ORDER BY found DESC LIMIT 1000")

    def pipeline(self, _):
        got = {}
        for r in self.db.q("SELECT * FROM outcomes"):
            got.setdefault(r["queue_id"], set()).add(r["kind"])
        out = self.rows("SELECT id, kind, title, link, acted, recipient, body FROM queue WHERE status='sent' AND kind IN('application','founder','linkedin') ORDER BY acted DESC LIMIT 500")
        for q in out:
            have = got.get(q["id"], ())
            q["stage"] = next((s for s in ("rejected", "offer", "interview", "reply") if s in have), "sent")
        return out

    def insights(self, _):
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=13)
        a, floor = start.timestamp(), self.ctx.cfg["limits"]["min_score"]
        per = lambda sql, *x: {r["d"]: r["n"] for r in self.db.q(sql, *x)}
        day = lambda col: f"strftime('%Y-%m-%d',{col},'unixepoch','localtime')"
        found = per(f"SELECT {day('found')} d, COUNT(*) n FROM jobs WHERE found>=? AND status<>'duplicate' GROUP BY d", a)
        good = per(f"SELECT {day('found')} d, COUNT(*) n FROM jobs WHERE found>=? AND score>=? GROUP BY d", a, floor)
        sent = per(f"SELECT {day('acted')} d, COUNT(*) n FROM queue WHERE status='sent' AND acted>=? GROUP BY d", a)
        usd = per("SELECT day d, usd n FROM spend WHERE day>=?", f"{start:%Y-%m-%d}")
        days = [f"{start + timedelta(days=i):%Y-%m-%d}" for i in range(14)]
        n = lambda sql, *x: self.db.one(sql, *x)[0] or 0
        return {"days": [{"day": d, "found": found.get(d, 0), "good": good.get(d, 0), "sent": sent.get(d, 0), "usd": round(usd.get(d, 0), 2)} for d in days],
                "hours": self.rows("SELECT CAST(strftime('%H',started,'unixepoch','localtime') AS INT) hour, agent, COUNT(*) n FROM runs WHERE started>? GROUP BY 1,2", time.time() - 86400),
                "sources": self.rows("SELECT source, COUNT(*) n, SUM(COALESCE(score,0)>=?) good FROM jobs WHERE status<>'duplicate' GROUP BY source ORDER BY n DESC LIMIT 8", floor),
                "funnel": [{"step": "Jobs found", "n": n("SELECT COUNT(*) FROM jobs WHERE status<>'duplicate'")},
                           {"step": "Good fit", "n": n("SELECT COUNT(*) FROM jobs WHERE score>=? OR status IN('drafted','applied')", floor)},
                           {"step": "Sent", "n": n("SELECT COUNT(*) FROM queue WHERE kind IN('application','founder','linkedin') AND status='sent'")},
                           {"step": "Interviews", "n": n("SELECT COUNT(DISTINCT queue_id) FROM outcomes WHERE kind='interview'")},
                           {"step": "Offers", "n": n("SELECT COUNT(DISTINCT queue_id) FROM outcomes WHERE kind='offer'")}],
                "emails": n("SELECT COUNT(*) FROM queue WHERE kind='founder' AND status='sent'"), "replies": n("SELECT COUNT(*) FROM outcomes WHERE kind='reply'")}

    def briefs(self, _):
        now = datetime.now()
        old = sorted(FOLDER.glob("*.md"), reverse=True)[:21] if FOLDER.exists() and not self.sample else []
        return [{"name": "Today so far", "text": compose(self.ctx, now)}, {"name": "Last 7 days", "text": review(self.ctx, now)}] + [{"name": f.stem, "text": f.read_text()} for f in old]

    def settings(self, _):
        c = self.ctx.cfg
        return {"limits": {k: {"value": c["limits"][k], "min": lo, "max": hi} for k, (lo, hi) in self.ctx.LIMITS.items()},
                "feeds": self.rows("SELECT kind, token, fails FROM feeds ORDER BY token"), "facts": self.ctx.profile["facts"],
                "search": {k: c["search"][k] for k in ("season", "roles", "locations")}}

    # --- doing

    def do(self, f):
        """One change you asked for. Returns {ok, message}."""
        what, qid = f.get("do"), f.get("id")
        s = lambda k: str(f.get(k) or "")
        if what == "visit":
            self.db.run("INSERT INTO visits VALUES(?)", time.time())
            return True, ""
        self.db.run("INSERT INTO visits VALUES(?)", time.time())
        if what in ("send", "reject", "done") and isinstance(qid, int):
            msg = act(self.ctx, qid, what, s("recipient"), s("subject"), s("body"))
            return msg.startswith(("Sent to", "Skipped", "Marked")), msg
        if what == "restore" and isinstance(qid, int):
            n = self.db.run("UPDATE queue SET status='pending', acted=NULL WHERE id=? AND status='rejected'", qid)
            return bool(n), "Back in your queue." if n else "That item cannot be restored."
        if what in ("answers", "fill") and isinstance(qid, int):
            self.db.run("UPDATE queue SET body=? WHERE id=? AND kind='application' AND status='pending'", s("body"), qid)
            msg = forms.keep(self.ctx, qid, {f"a{k}": str(v) for k, v in (f.get("answers") or {}).items()})
            if msg != "Answers saved." or what == "answers":
                return msg == "Answers saved.", msg
            msg = "Sample data: no window is opened." if self.sample else forms.start_fill(self.ctx, qid)
            return msg.startswith("Opening"), msg
        if what == "rescore" and isinstance(qid, int):
            msg = rescore(self.ctx, qid, s("post"))
            return "rebuilt" in msg, msg
        if what == "stage" and isinstance(qid, int):
            return self.stage(qid, s("stage"))
        if what in ("want", "dismiss") and isinstance(qid, int):
            sql = "UPDATE jobs SET wanted=1, status='scored' WHERE id=? AND status IN('scored','new','dismissed')" if what == "want" else "UPDATE jobs SET wanted=0, status='dismissed' WHERE id=? AND status IN('scored','new')"
            n = self.db.run(sql, qid)
            return bool(n), ("The writer will prepare this one next." if what == "want" else "Dismissed.") if n else "That job has already moved on."
        if what == "addjob":
            return self.addjob(s("url").strip(), s("title").strip(), s("company").strip(), s("description").strip())
        if what == "run" and s("agent") in AGENTS and not self.sample:
            if self.ctx.live.get(s("agent"), {}).get("running"):
                return False, "It is already running."
            threading.Thread(target=run_once, args=(self.ctx, s("agent")), daemon=True).start()
            return True, f"Started {s('agent')}."
        if what == "set":
            return self.set(s("key"), f.get("value"))
        return False, "Nothing to do."

    def stage(self, qid, stage):
        if stage not in ("sent", "reply", *OUTCOMES) or not self.db.one("SELECT 1 FROM queue WHERE id=? AND status='sent'", qid):
            return False, "Unknown stage."
        # Moving back clears later results. Moving on keeps the earlier ones, so an offer still counts as an interview.
        order = ["reply", "interview", "offer"]
        keep = [] if stage == "sent" else order if stage == "rejected" else order[:order.index(stage) + 1]
        for k in (*order, "rejected"):
            if k not in keep and k != stage:
                self.db.run("DELETE FROM outcomes WHERE queue_id=? AND kind=?", qid, k)
        if stage != "sent":
            self.db.run("INSERT OR IGNORE INTO outcomes VALUES(?,?,?)", qid, stage, time.time())
        return True, "Moved."

    def addjob(self, url, title, company, description):
        if not title or not url.startswith(("http://", "https://")):
            return False, "Add a title and a full link starting with https://."
        if not self.db.add_job(title, url, company, "", description, "added by you"):
            return False, "That job is already in your list."
        self.db.run("UPDATE jobs SET wanted=1, status='scored', why='You added this one' WHERE id=(SELECT MAX(id) FROM jobs)")
        return True, "Added. The writer will prepare it next."

    def set(self, key, value):
        group, _, name = key.partition(".")
        lo, hi = {"limits": self.ctx.LIMITS.get(name), "every": (5, 1440), "paused": (0, 1)}.get(group) or (None, None)
        if lo is None or group != "limits" and name not in self.ctx.cfg["agents"]:
            return False, "Unknown setting."
        try:
            value = float(value)
        except (TypeError, ValueError):
            return False, "Enter a number."
        if not lo <= value <= hi:
            return False, f"Choose a value from {lo} to {hi}."
        self.db.run("INSERT OR REPLACE INTO settings VALUES(?,?)", key, value)
        self.ctx.overrides()
        return True, "Saved."


READS = ("live", "queue", "jobs", "people", "pipeline", "insights", "briefs", "settings")


def serve(ctx, port=8080, bind=None, sample=False):
    api, token = Api(ctx, sample), secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, data=b"", kind="application/json", **headers):
            if not isinstance(data, bytes):
                data = json.dumps(data).encode()
            self.send_response(code)
            for k, v in {"Content-Type": kind, "Content-Length": len(data), "X-Content-Type-Options": "nosniff", "Content-Security-Policy": CSP,
                         "Referrer-Policy": "no-referrer", "Cache-Control": "no-store", **headers}.items():
                self.send_header(k, str(v))
            self.end_headers()
            self.wfile.write(data)

        def local(self):   # blocks other websites from reaching the dashboard through your browser
            ok = (urlsplit("//" + self.headers.get("Host", "")).hostname or "") in ("localhost", "127.0.0.1")
            if not ok:
                self.reply(403, {"message": "Open this at http://localhost:8080"})
            return ok

        def do_GET(self):
            if not self.local():
                return
            u = urlsplit(self.path)
            name = u.path.removeprefix("/api/")
            if u.path == "/api/session":
                return self.reply(200, {"token": token})
            if u.path.startswith("/api/"):
                if name not in READS:
                    return self.reply(404, {"message": "Not found"})
                try:
                    return self.reply(200, getattr(api, name)(None))
                except (BrokenPipeError, ConnectionResetError):
                    return
                except Exception as e:
                    print("dashboard:", type(e).__name__, e, flush=True)
                    return self.reply(500, {"message": "The harness could not read that."})
            if u.path == "/resume":
                return self.pdf(parse_qs(u.query).get("id", [""])[0])
            f = (DIST / u.path.lstrip("/")).resolve()
            if not f.is_relative_to(DIST.resolve()) or not f.is_file():
                f = DIST / "index.html"          # the app's own pages, such as /jobs
            if not f.is_file():
                return self.reply(503, b"The web app has not been built. Run: cd web && npm install && npm run build", "text/plain")
            cache = {"Cache-Control": "max-age=31536000, immutable"} if f.parent.name == "assets" else {}
            self.reply(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"), **cache)

        def pdf(self, qid):
            row = ctx.db.one("SELECT resume FROM queue WHERE id=?", int(qid)) if qid.isdigit() else None
            f = locate(row["resume"]).resolve() if row and row["resume"] else None
            if not f or not f.is_relative_to((ROOT / "data" / "resumes").resolve()) or not f.exists():
                return self.reply(404, {"message": "No resume here"})
            self.reply(200, f.read_bytes(), "application/pdf", **{"Content-Disposition": f'inline; filename="{f.name}"'})

        def do_POST(self):
            if not self.local():
                return
            size = int(self.headers.get("Content-Length") or 0)
            if size > 200_000:
                return self.reply(413, {"message": "Too large"})
            raw = self.rfile.read(size)
            if not secrets.compare_digest((self.headers.get("X-Token") or "").encode(), token.encode()):
                return self.reply(403, {"message": "The harness restarted. Reload this page."})
            try:
                f = json.loads(raw)
                assert isinstance(f, dict)
            except (ValueError, AssertionError):
                return self.reply(400, {"message": "Nothing to do"})
            if self.path != "/api/do":
                return self.reply(404, {"message": "Not found"})
            try:
                ok, msg = api.do(f)
            except Exception as e:
                ok, msg = False, f"That did not work: {e}"[:200]
            self.reply(200, {"ok": ok, "message": msg})

    return ThreadingHTTPServer((bind or os.environ.get("DASHBOARD_BIND", "127.0.0.1"), port), Handler)
