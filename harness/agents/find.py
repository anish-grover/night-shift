"""Agents that find openings."""
import re, time

import requests

from ..core import FEED_PATTERNS, norm, rows, strip, url_key

INTERN = re.compile(r"\b(intern|interns|internship|internships|trainee|working student|placement|co-?op)\b", re.I)


def in_area(ctx, location):
    s, loc = ctx.cfg["search"], f" {norm(location)} "
    return any(f" {norm(x)} " in loc for x in s["locations"]) or (s["allow_remote"] and " remote " in loc)


def read_feed(web, kind, token, country="", code=""):
    """Yield (title, url, location, description) from a public job feed."""
    if kind == "greenhouse":
        for j in web.json("GET", f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true")["jobs"]:
            yield j["title"], j["absolute_url"], (j.get("location") or {}).get("name", ""), strip(j.get("content"))
    elif kind == "lever":
        for j in web.json("GET", f"https://api.lever.co/v0/postings/{token}?mode=json"):
            yield j["text"], j["hostedUrl"], (j.get("categories") or {}).get("location", ""), j.get("descriptionPlain", "")
    elif kind == "ashby":
        for j in web.json("GET", f"https://api.ashbyhq.com/posting-api/job-board/{token}")["jobs"]:
            where = "; ".join([j.get("location") or ""] + [x.get("location", "") for x in j.get("secondaryLocations") or []])
            yield j["title"], j["jobUrl"], where, j.get("descriptionPlain", "")
    elif kind == "workable":
        for j in web.json("GET", f"https://apply.workable.com/api/v1/widget/accounts/{token}?details=true")["jobs"]:
            where = ", ".join(x for x in (j.get("city"), j.get("country"), "Remote" if j.get("telecommuting") else "") if x)
            yield j["title"], j["url"], where, strip(j.get("description"))
    elif kind == "smartrecruiters":
        for j in web.json("GET", f"https://api.smartrecruiters.com/v1/companies/{token}/postings?country={code.lower()}&limit=100")["content"]:
            yield j["name"], f"https://jobs.smartrecruiters.com/{token}/{j['id']}", f"{(j.get('location') or {}).get('city', '')}, {country}", ""

    elif kind == "workday":             # token is host/site
        host, site = token.split("/")
        base = f"https://{host}/wday/cxs/{host.split('.')[0]}/{site}"
        for start in (0, 20, 40):
            found = web.json("POST", f"{base}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": start, "searchText": f"intern {country}"})["jobPostings"]
            for j in found:
                path = j.get("externalPath") or ""
                if not path.startswith("/job/"):
                    continue
                # A job in several places says only "2 Locations", but its link names the first.
                where = f"{j.get('locationsText') or ''} ({path.split('/')[2].replace('-', ' ')})"
                text = ""
                if INTERN.search(j.get("title") or ""):
                    text = strip(web.json("GET", base + path)["jobPostingInfo"].get("jobDescription"))
                yield j.get("title") or "", f"https://{host}/{site}{path}", where, text
            if len(found) < 20:
                break


FULL_FEEDS = ("greenhouse", "lever", "ashby", "workable")     # these list every open job


def compare(ctx, feed, listed):
    """A company's own feed is the best proof that a job is open or gone. An empty feed proves nothing."""
    if feed["kind"] not in FULL_FEEDS or not listed:
        return
    pattern = dict(FEED_PATTERNS)[feed["kind"]]
    for j in ctx.db.q("SELECT id, url FROM jobs WHERE status IN('new','scored','drafted')"):
        m = pattern.match(j["url"])
        if m and m[1].lower() == feed["token"].lower():
            if url_key(j["url"]) in listed:
                ctx.db.run("UPDATE jobs SET live='open', checked=? WHERE id=?", time.time(), j["id"])
            else:
                ctx.db.close_job(j["id"], "No longer in the company's own job list")


GONE = re.compile(r"no longer (accepting applications|available|open|active)|(position|job|role|vacancy|posting) (has been|is|was) (now )?(filled|closed|expired|removed)"
                  r"|this (job|position|posting) has expired|applications (are|have) (now )?closed|page (you.{0,30} )?(was |is )?not found|can.t find that", re.I)


def look(ctx, url):
    """Is this posting still up? Returns open, closed or unknown."""
    try:
        end, source = ctx.web.source(url)
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else 0
        return "closed" if code in (404, 410) else "unknown"
    except (requests.RequestException, OSError, ValueError):
        return "unknown"
    text = strip(source)
    if GONE.search(text[:6000]) or "error=true" in end:
        return "closed"
    return "open" if len(text) > 400 else "unknown"      # a near-empty page is drawn by scripts, so it proves nothing


def checker(ctx):
    """Re-check every job you might still apply to, twice a day. No AI cost."""
    done = 0
    for j in ctx.db.q("""SELECT * FROM jobs WHERE status IN('new','scored','drafted') AND (score IS NULL OR score>=? OR wanted=1) AND checked<?
                         ORDER BY status='drafted' DESC, checked LIMIT 25""", ctx.cfg["limits"]["min_score"], time.time() - 12 * 3600):
        ctx.say(f"Checking that {j['title']} at {j['company']} is still open")
        state = look(ctx, j["url"])
        if state == "closed":
            ctx.db.close_job(j["id"])
            done += 1
        else:
            ctx.db.run("UPDATE jobs SET live=?, checked=? WHERE id=?", state, time.time(), j["id"])
    return done


def careers(ctx):
    s, found, errors = ctx.cfg["search"], 0, 0
    feeds = ctx.db.q("SELECT * FROM feeds WHERE fails<5")
    for f in feeds:
        if f["kind"] == "workday":          # these sites limit automated reading, so ask every 3 hours
            last = ctx.db.one("SELECT n FROM cursors WHERE name=?", f"read:{f['token']}")
            if last and time.time() - last["n"] < 3 * 3600:
                continue
            ctx.db.run("INSERT OR REPLACE INTO cursors VALUES(?,?)", f"read:{f['token']}", int(time.time()))
        ctx.say(f"Reading jobs at {f['token'].split('.')[0]}")
        try:
            listed = set()
            for title, url, loc, text in read_feed(ctx.web, f["kind"], f["token"], s["country"], s["country_code"]):
                listed.add(url_key(url))
                if INTERN.search(title) and in_area(ctx, loc):
                    found += ctx.db.add_job(title, url, f["token"].split(".")[0], loc, text or "", f["kind"])
            ctx.db.run("UPDATE feeds SET fails=0 WHERE kind=? AND token=?", f["kind"], f["token"])
            compare(ctx, f, listed)
        except requests.HTTPError as e:     # the board is gone: give up after 5 tries
            errors += 1
            code = e.response.status_code if e.response is not None else 404
            if code == 429 or code >= 500:  # busy or down, not gone
                continue
            ctx.db.run("UPDATE feeds SET fails=fails+1 WHERE kind=? AND token=?", f["kind"], f["token"])
        except (requests.RequestException, KeyError, TypeError, ValueError):
            errors += 1                     # network trouble or odd data: keep trying
    if feeds and errors == len(feeds):
        raise RuntimeError("No company feed could be read")
    return found


JOB_SHAPE = '{"jobs":[{"title":"","company":"","location":"","url":"direct link to the posting","summary":"skills asked for, eligibility, dates, pay, deadline, visa"}]}'


def save(ctx, answer, source, text=None):
    n = 0
    for j in rows(answer, "jobs"):
        url = j.get("url", "")
        if text is not None and url not in text:
            continue   # the link must really be in the email
        n += ctx.db.add_job(j.get("title", ""), url, j.get("company", ""), j.get("location", ""), j.get("summary", ""), source)
    return n


def webscout(ctx):
    ctx.llm.ready()
    s = ctx.cfg["search"]
    where = ctx.db.rotate("webscout", s["web_sources"])
    ctx.say(f"Searching the web: {where}")
    answer = ctx.llm.ask(f"""Find internships that are open now for {s['season']} in {', '.join(s['locations'])}.
Look at: {where}. Roles: {', '.join(s['roles'])}. The candidate is {s['candidate']}.
Only list postings you actually saw in search results, with their real link: the page for that one job, on the employer's own site where possible. Leave out closed, senior and full-time roles,
and anything that asks applicants for money. An empty list is a good answer. Return {JOB_SHAPE}""", searches=6)
    return save(ctx, answer, "web search")


def boards(ctx):
    ctx.llm.ready()
    s, found = ctx.cfg["search"], 0
    for m in ctx.mail.search(f"from:({' OR '.join(ctx.cfg['alert_senders'])}) newer_than:3d"):
        key = "mail:" + (m["id"] or norm(m["from"] + m["subject"]))
        if ctx.db.one("SELECT 1 FROM seen WHERE key=?", key):
            continue
        ctx.say(f"Reading alert: {m['subject']}")
        text = m["text"][:30000]
        answer = ctx.llm.ask(f"""List the internships in this job-alert email that are based in {', '.join(s['locations'])}{' or are remote' if s['allow_remote'] else ''}.
Skip competitions, courses and adverts. Copy each url exactly from the square brackets beside it. Return {JOB_SHAPE}
<data>Subject: {m['subject']}
{text}</data>""", model="fast")
        found += save(ctx, answer, m["from"].split("@")[-1], text)
        ctx.db.run("INSERT OR IGNORE INTO seen VALUES(?)", key)
    return found
