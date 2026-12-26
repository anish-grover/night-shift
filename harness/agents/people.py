"""Agents that find people and their published business emails, using free sources only.
They never open LinkedIn: you do that from the dashboard."""
import html, re
from urllib.parse import unquote, urljoin, urlsplit

import requests

from ..core import clean_address, norm, rows

SHAPE = '{"people":[{"name":"full name","role":"","company":"","url":"public profile or company page","email":"only if published on a page you saw, else empty","evidence":"page where you saw this","note":"one specific, recent, work-related fact about the company or team"}]}'
NO_EMAIL = "No published email found. Add one to send."
RULE = "Only list people you saw named in search results in a current role. Never guess a name or build an email address from a pattern. Business information only, nothing personal. An empty list is a good answer."


def store(ctx, answer, kind, source):
    n = 0
    for p in rows(answer, "people"):
        contact = p.get("email", "") if p.get("evidence", "").startswith("http") else ""
        n += ctx.db.add_person(p.get("name", ""), p.get("company", ""), kind, p.get("role", ""), p.get("url", ""),
                               contact, p.get("evidence", ""), p.get("note", ""), source)
    return n


def search(ctx, kind, prompt):
    ctx.llm.ready()
    return store(ctx, ctx.llm.ask(prompt, searches=5), kind, "web search")


def linkedin(ctx):
    # Companies with a good open job come first, then general UAE recruiters.
    row = ctx.db.one("""SELECT company FROM jobs j WHERE score>=? AND company<>'' AND NOT EXISTS
        (SELECT 1 FROM seen WHERE key='people:'||lower(j.company)) ORDER BY score DESC LIMIT 1""", ctx.cfg["limits"]["min_score"])
    target = f"at {row['company']} in the UAE" if row else "at UAE technology and AI companies that hire interns"
    n = search(ctx, "recruiter", f"Find up to 5 recruiters, early-careers leads or engineering and AI managers {target} whom a student could message about an internship. {RULE} Return {SHAPE}")
    if row:
        ctx.db.run("INSERT OR IGNORE INTO seen VALUES('people:'||lower(?))", row["company"])
    return n


def founders(ctx):
    theme = ctx.db.rotate("founders", ["AI agents and automation", "health technology", "fintech", "property technology",
                                       "logistics and mobility", "education technology", "robotics and hardware", "Hub71 companies", "DIFC and in5 companies"])
    return search(ctx, "founder", f"Find up to 5 founders or CTOs of startups based in Dubai or Abu Dhabi working on {theme} that recently launched, raised or are hiring. Look for a contact email published on the company's own site. {RULE} Return {SHAPE}")


ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SKIP = re.compile(r"^(no-?reply|do-?not-?reply|privacy|dpo|gdpr|legal|abuse|security|support|help|billing|sales|press|media|unsubscribe|example|email|name|you)\b")
USEFUL = ("founder", "career", "job", "talent", "hr", "hello", "hi", "contact", "info", "team")


def host(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def pick(source, site, name):
    """The best address written on this page that belongs to the company's own site, or ''."""
    text = unquote(html.unescape(source)).lower()
    found = {e for e in map(clean_address, (x.strip(".") for x in ADDRESS.findall(text)))
             if e and not SKIP.match(e) and (e.split("@")[1] == site or e.split("@")[1].endswith("." + site))}
    first = (norm(name).split() or ["?"])[0]
    rank = lambda e: (first not in e.split("@")[0], next((i for i, w in enumerate(USEFUL) if e.startswith(w)), 99), e)
    return min(found, key=rank, default="")


def published(ctx, site_url, name, company, extra=""):
    """Read a few public pages of a company's site. Returns (email, page), ('', page) if it shows none, or ('', '') if it could not be read."""
    try:
        final, home = ctx.web.source(site_url)
    except (requests.RequestException, OSError, ValueError):     # refused, blocked or offline
        return "", ""
    site = host(final)
    word = (norm(re.sub(r"\(.*", "", company)).removeprefix("the ").split() or ["?"])[0]
    if word not in norm(home) and word not in site:              # not this company's site
        return "", ""
    links = [urljoin(final, x) for x in re.findall(r"""href=["']([^"'#]+)""", home) if re.search(r"contact|about|team|career|jobs|imprint", x, re.I)]
    links = [x for x in [extra, *links, urljoin(final, "/contact")] if x and host(x) == site]
    best = (pick(home, site, name), final)
    for url in [] if best[0] else list(dict.fromkeys(links))[:4]:
        try:
            page, source = ctx.web.source(url)
        except (requests.RequestException, OSError, ValueError):
            continue
        if host(page) == site and pick(source, site, name):
            return pick(source, site, name), page
    return best


def tries(ctx, person_id):
    name = f"contact:{person_id}"
    ctx.db.run("INSERT INTO cursors VALUES(?,1) ON CONFLICT(name) DO UPDATE SET n=n+1", name)
    return ctx.db.one("SELECT n FROM cursors WHERE name=?", name)["n"]


def contacts(ctx):
    """Find a published email for founders who have none. If there is none, switch that person to a LinkedIn note."""
    due = ctx.db.q("SELECT * FROM people WHERE kind='founder' AND email='' AND status IN('new','drafted') ORDER BY found DESC LIMIT 20")
    due = [p for p in due if not ctx.db.one("SELECT 1 FROM queue WHERE person_id=? AND kind='founder' AND (recipient<>'' OR status<>'pending')", p["id"])][:3]
    if not due:
        return 0
    ctx.llm.ready()
    listing = "\n".join(f"id {p['id']}: {p['name']}, {p['role']} at {p['company']}" for p in due)
    answer = ctx.llm.ask(f"""Search the web for each company below, at least once each, and find its own official website and the page on that site that shows a contact email, if you saw one.
News about a funding round often names the website. Never guess an address or a website. Leave a field empty if unsure.
Return {{"companies":[{{"id":1,"website":"https://...","contact_page":""}}]}}
<data>{listing}</data>""", searches=6)
    sites = {str(r.get("id")): r for r in rows(answer, "companies")}
    made = 0
    for p in due:
        r = sites.get(str(p["id"]), {})
        email, page = published(ctx, r["website"], p["name"], p["company"], r.get("contact_page", "")) if str(r.get("website", "")).startswith("http") else ("", "")
        if email:
            ctx.db.run("UPDATE people SET email=? WHERE id=?", email, p["id"])
            ctx.db.run("""UPDATE queue SET recipient=?, error=TRIM(REPLACE(error,?,'')||?) WHERE person_id=? AND kind='founder' AND status='pending' AND recipient=''""",
                       email, NO_EMAIL, f" Address found on {page}", p["id"])
            made += 1
        elif not page and tries(ctx, p["id"]) < 3:
            continue                                             # its website was not found or not readable: try again later
        else:
            ctx.db.run("UPDATE queue SET status='rejected', error='No published email, moved to LinkedIn' WHERE person_id=? AND kind='founder' AND status='pending' AND recipient=''", p["id"])
            ctx.db.run("UPDATE people SET kind='recruiter', status='new' WHERE id=?", p["id"])
    return made
