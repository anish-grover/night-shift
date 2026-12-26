"""Application forms. `plan` reads a form and prepares answers without typing anything.
`fill` runs only when you press the button: it fills a Chrome window you can see and
stops. Nothing here can press Submit, and bot checks are left to you."""
import json, os, re, sys, threading, time

from ..actions import act
from ..core import FEED_PATTERNS, WORKER, Skip, norm, public, rows
from ..resume import locate

SITES = ("greenhouse", "lever", "ashby")

# Your legal status, identity, pay and declarations: never guessed, never reused from another job.
YOURS = re.compile(r"visa|sponsor|authori[sz]|right to work|eligib\w* to work|legally|work permit|residen|citizen|national|passport|gender|\bsex\b|pronoun|\brace\b|ethnic|"
                   r"religio|disab|veteran|orientation|transgender|marital|criminal|convict|salary|compensation|\bpay\b|stipend|birth|\bage\b|consent|agree|"
                   r"privacy|acknowledg|certif|declar|confirm|accura|hear about|referr|relative|sexual|belief|caregiv|accommodation|health|\bc?gpa\b|grade point|percentage|previously|ever (worked|applied)", re.I)

READ = r"""() => {
 const txt = e => (e ? e.innerText || e.textContent || '' : '').replace(/\s+/g,' ').replace(/[✱*]+\s*$/,'').trim();
 const seen = {}, out = [];
 const near = e => { for (let p = e.parentElement, i = 0; p && i < 7; p = p.parentElement, i++) {
   const l = p.querySelector(':scope > legend, :scope > label, :scope > .application-label, :scope > div > .application-label, :scope > [class*=label]');
   if (l && !l.contains(e) && txt(l) && !(l.htmlFor && l.htmlFor !== e.id && document.getElementById(l.htmlFor))) return l; } return null; };
 let n = 0;
 for (const e of document.querySelectorAll('input,textarea,select')) {
   const type = e.tagName === 'SELECT' ? 'select' : e.tagName === 'TEXTAREA' ? 'long' : e.getAttribute('role') === 'combobox' ? 'combo' : e.type;
   if (['hidden','submit','button','search','image','reset','password'].includes(type) || /recaptcha|hcaptcha|^iti-/i.test(e.name + e.id) || e.disabled) continue;
   if (type !== 'file' && e.getAttribute('aria-hidden') === 'true') continue;
   const own = e.labels && e.labels[0], group = type === 'radio' || type === 'checkbox';
   const by = (e.getAttribute('aria-labelledby') || '').split(' ').map(i => txt(document.getElementById(i))).join(' ').trim();
   if (group) {
     const lab = near(e.closest('label') || e) , fs = e.closest('fieldset'), head = fs && fs.querySelector('legend') || lab;
     const id = e.name || (head && txt(head)) || 'g' + n, opt = txt(own) || e.getAttribute('aria-label') || e.value;
     if (!seen[id]) { seen[id] = {label: txt(head) || opt, type, required: false, options: [], at: []}; out.push(seen[id]); }
     e.dataset.h = n; seen[id].options.push(opt); seen[id].at.push(n++);
     seen[id].required ||= e.required || e.getAttribute('aria-required') === 'true' || /[*✱]\s*$/.test((head && head.innerText || '').trim());
     continue; }
   let label = type === 'file' ? (/cover/i.test(e.id + e.name) ? 'Cover letter' : /resume|cv/i.test(e.id + e.name) ? 'Resume' : txt(near(e))) : by || txt(own) || e.getAttribute('aria-label') || txt(near(e)) || e.placeholder;
   if (!label) continue;
   e.dataset.h = n;
   const mark = (own && own.innerText || near(e) && near(e).innerText || '');
   out.push({label, type: ['email','tel','url','number'].includes(type) ? 'text' : type, at: [n++],
     required: e.required || e.getAttribute('aria-required') === 'true' || /[*✱]\s*$/.test(mark.trim()),
     options: type === 'select' ? [...e.options].map(o => o.text.trim()).filter(t => t && !/^(select|choose|--)/i.test(t)) : []});
 }
 return out; }"""


def site(url):
    return next((k for k, pat in FEED_PATTERNS if k in SITES and pat.match(url)), None)


def form_url(url):
    base = url.split("?")[0].rstrip("/")
    return {"lever": f"{base.removesuffix('/apply')}/apply", "ashby": f"{base.removesuffix('/application')}/application"}.get(site(url), url)


def browser(p, visible):
    kw = {"headless": not visible}
    try:
        return p.chromium.launch(channel="chrome", **kw)
    except Exception as e:
        raise Skip("Google Chrome could not be opened, so forms cannot be read") from e


def at(page, n):
    return page.locator(f'[data-h="{n}"]')


def read(page, url):
    """Open the form and list its questions."""
    page.goto(url, timeout=30000, wait_until="domcontentloaded")
    try:
        page.wait_for_selector("input[type=email], input[name=email], #email", timeout=12000, state="attached")
    except Exception:
        return []
    page.wait_for_timeout(1500)
    return page.evaluate(READ)


def choices(page, n):
    """Open a drop-down to see its options, then close it."""
    box = at(page, n)
    box.click(timeout=3000)
    page.wait_for_timeout(350)
    found = page.locator('[role="option"]:visible').all_inner_texts()[:300]
    page.keyboard.press("Escape")
    return [x.strip() for x in found if x.strip()]


def known(ctx, label, kind):
    """Answers that come straight from your profile."""
    f, s = ctx.profile.get("form") or {}, norm(label)
    if kind == "file":
        return "resume" if s in ("resume", "resume cv", "cv") else ""
    first, _, last = ctx.profile["name"].partition(" ")
    table = [(r"^(legal )?first name|^given name", first), (r"^(legal )?last name|^surname|^family name", last), (r"^(full |your |legal )?name$", ctx.profile["name"]),
             (r"^e ?mail( address)?$", os.environ.get("GMAIL_ADDRESS", "")), (r"^(mobile |phone)( number)?$|^(mobile|phone) number", f.get("phone", "")), (r"^country$", f.get("country", "")),
             (r"^(current )?(location|city)( city)?$", f.get("city", "")), (r"linkedin", ctx.profile["linkedin"]),
             (r"github|^(personal )?(website|portfolio)( url)?$", ctx.profile["github"]),
             (r"^(current )?(school|university|college)( name)?$", f.get("university", ""))]
    return next((v for pat, v in table if re.search(pat, s)), "")


def pick(answer, options):
    """The form's own wording for an answer, or nothing if it is not one of the choices."""
    a = norm(answer)
    return next((o for o in options if norm(o) == a), "") if a else ""


def answers(ctx, q, job, fields):
    """Fill in what your profile and earlier answers settle, ask Claude about the rest, leave you what is yours."""
    ask = []
    for i, f in enumerate(fields):
        f["answer"], f["how"] = known(ctx, f["label"], f["type"]), "profile"
        if f["type"] == "long" and "cover letter" in norm(f["label"]):
            f["answer"], f["how"] = q["body"], "cover note"
        if f["answer"] and f["options"] and f["type"] != "combo":
            f["answer"] = pick(f["answer"], f["options"])
        if f["answer"] or f["type"] == "file":
            continue
        f["how"] = "yours"
        if YOURS.search(f["label"]):
            continue
        old = ctx.db.one("SELECT answer FROM answers WHERE question=?", norm(f["label"]))
        if old and (not f["options"] or pick(old["answer"], f["options"])):
            f["answer"], f["how"] = old["answer"], "your earlier answer"
        elif f["required"]:
            ask.append((i, f))
    if not ask:
        return fields
    listing = "\n".join(f"{i}. {f['label']}" + (f" Choose one of: {json.dumps(f['options'][:80])}" if f["options"] else "") for i, f in ask)
    a = ctx.llm.ask(f"""Answer these application-form questions as the candidate, using only the facts listed. Never invent or estimate a fact, date or number.
If the facts do not settle a question, return an empty answer. Copy a choice exactly as written; where several apply, separate them with ;. For open questions such as "why us", write under 90 plain words from the facts.
Candidate:
{ctx.about_me()}
Return {{"answers":[{{"n":0,"answer":""}}]}}
<data>{job['title']} at {job['company']}
{(job['description'] or '')[:3000]}

Questions:
{listing}</data>""")
    by = dict(ask)
    for r in rows(a, "answers"):
        try:
            f = by[int(r["n"])]
        except (KeyError, ValueError):
            continue
        text = str(r.get("answer", "")).strip()
        if f["type"] == "checkbox":
            text = "; ".join(x for x in (pick(t, f["options"]) for t in text.split(";")) if x)
        elif f["options"]:
            text = pick(text, f["options"])
        f["answer"] = text[:3000]
        if f["answer"]:
            f["how"] = "drafted, please check"
    return fields


def save(ctx, qid, state, fields=(), note=""):
    ctx.db.run("INSERT OR REPLACE INTO forms VALUES(?,?,?,?,?)", qid, state, json.dumps(list(fields)), note, time.time())


def plan(ctx):
    """Read the forms of waiting applications. Nothing is typed or uploaded here."""
    todo = ctx.db.q("""SELECT q.* FROM queue q LEFT JOIN forms f ON f.queue_id=q.id WHERE q.kind='application' AND q.status='pending'
        AND (f.queue_id IS NULL OR (f.state='retry' AND f.at<?)) ORDER BY q.score DESC LIMIT 3""", time.time() - 3 * 3600)
    work = []
    for q in todo:
        if site(q["link"]):
            work.append(q)
        else:
            save(ctx, q["id"], "byhand", note="This site's form has to be filled in by you.")
    if not work:
        return 0
    ctx.llm.ready()
    from playwright.sync_api import sync_playwright
    made = 0
    with sync_playwright() as p:
        b = browser(p, False)
        for q in work:
            job = ctx.db.one("SELECT * FROM jobs WHERE id=?", q["job_id"])
            ctx.say(f"Reading the form for {q['title']}")
            try:
                public(q["link"])
                page = b.new_page()
                fields = read(page, form_url(q["link"]))
                for f in fields:
                    if f["type"] == "combo":
                        try:
                            f["options"] = choices(page, f["at"][0])
                        except Exception:
                            pass        # it stays a question for you
                page.close()
            except Exception as e:
                save(ctx, q["id"], "retry", note=f"The form could not be read: {type(e).__name__}. It will be tried again.")
                continue
            if not fields:
                save(ctx, q["id"], "byhand", note="No form was found on the page, so open it yourself.")
                continue
            save(ctx, q["id"], "ready", answers(ctx, q, job, fields))
            made += 1
        b.close()
    return made


def keep(ctx, qid, form):
    """Save the answers you typed on the card. Yours are remembered for the same question elsewhere, except personal and legal ones."""
    row = ctx.db.one("SELECT f.* FROM forms f JOIN queue q ON q.id=f.queue_id WHERE f.queue_id=? AND q.status='pending'", qid)
    if not row or row["state"] not in ("ready", "filled"):
        return "This form is not ready."
    fields = json.loads(row["fields"])
    for i, f in enumerate(fields):
        new = form.get(f"a{i}")
        if new is None or new.strip() == f.get("answer", ""):
            continue
        f["answer"], f["how"] = new.strip(), "yours"
        if f["answer"] and not YOURS.search(f["label"]):
            ctx.db.run("INSERT OR REPLACE INTO answers VALUES(?,?,?)", norm(f["label"]), f["answer"], time.time())
    ctx.db.run("UPDATE forms SET fields=? WHERE queue_id=?", json.dumps(fields), qid)
    return "Answers saved."


def put(page, f, value, pdf):
    """Enter one answer. Returns True only if the form shows it."""
    box = at(page, f["at"][0])
    if f["type"] == "file":
        if value != "resume" or not pdf:
            return False
        box.set_input_files(str(pdf))
        return True
    if f["type"] == "select":
        box.select_option(label=value)
        return True
    if f["type"] in ("radio", "checkbox"):
        want = [norm(x) for x in ([value] if f["type"] == "radio" else value.split(";"))]
        hits = [n for n, o in zip(f["at"], f["options"]) if norm(o) in want]
        for n in hits:
            at(page, n).check(force=True, timeout=3000)
        return len(hits) == len(want)
    if f["type"] == "combo":
        box.click(timeout=3000)
        box.press_sequentially(value[:60], delay=25)
        for _ in range(12):                 # place look-ups take a moment
            page.wait_for_timeout(300)
            opts = page.locator('[role="option"]:visible')
            texts = opts.all_inner_texts()
            hit = next((i for i, t in enumerate(texts) if norm(t) == norm(value)), None)
            if hit is None and re.search(r"location|city", f["label"], re.I):
                hit = next((i for i, t in enumerate(texts) if norm(t).startswith(norm(value))), None)
            if hit is None and re.fullmatch(r"country", f["label"].strip(), re.I):
                hit = next((i for i, t in enumerate(texts) if re.sub(r"[\s\d+]+$", "", t).strip().lower() == value.lower()), None)
            if hit is not None:
                opts.nth(hit).click()
                return True
        page.keyboard.press("Escape")
        return False
    box.fill(value, timeout=5000)
    return box.input_value() == value or norm(box.input_value()).replace(" ", "") == norm(value).replace(" ", "")


def enter(page, url, saved, pdf):
    """Fill the open form from your saved answers. Returns (how many were filled, labels left for you)."""
    want, done, left = {}, 0, []
    for f in saved:
        want.setdefault((norm(f["label"]), f["type"]), f["answer"])
    fields = read(page, url)
    if not fields:
        raise RuntimeError("the form did not load")
    for f in fields:
        value = want.get((norm(f["label"]), f["type"]), "")
        ok = False
        if value:
            try:
                ok = put(page, f, value, pdf)
            except Exception:
                ok = False
        done += ok
        if not ok and (value or f["required"]):
            left.append(f["label"][:80])
    return done, left


THANKS = re.compile(r"thank(s| you) for (applying|your application|submitting)|application (was |has been )?(successfully )?(submitted|received)|received your application", re.I)
OPEN = set()        # applications with a window open now
GUARD = threading.Lock()


def fill(ctx, qid, visible=True):
    """You pressed the button: fill a visible window, then wait for you to submit or close it."""
    with GUARD:
        if qid in OPEN:
            return
        OPEN.add(qid)
    WORKER.name = "forms"
    note = lambda text, state="filled": ctx.db.run("UPDATE forms SET note=?, state=?, at=? WHERE queue_id=?", text, state, time.time(), qid)
    try:
        q = ctx.db.one("SELECT q.*, f.fields FROM queue q JOIN forms f ON f.queue_id=q.id WHERE q.id=? AND q.status='pending'", qid)
        if not q:
            return
        from playwright.sync_api import sync_playwright
        note("Opening a Chrome window and filling in the form.")
        with sync_playwright() as p:
            b = browser(p, visible)
            page = b.new_page(no_viewport=True) if visible else b.new_page()
            pdf = locate(q["resume"]) if q["resume"] else None
            done, left = enter(page, form_url(q["link"]), json.loads(q["fields"]), pdf if pdf and pdf.exists() else None)
            note(f"Filled in {done} answers. " + (f"Still yours to do: {'; '.join(left)}. " if left else "") + "Check everything in the Chrome window, then press Submit there.")
            while visible and b.is_connected() and not page.is_closed():
                page.wait_for_timeout(1500)
                if THANKS.search(page.inner_text("body")[:5000]) and not page.locator("input[type=email], input[name=email], #email").count():
                    act(ctx, qid, "done")
                    note("Submitted by you. The site confirmed it received the application.", "submitted")
                    page.wait_for_timeout(8000)
                    break
            b.close()
    except Exception as e:
        closed = "closed" in str(e).lower()
        if ctx.db.one("SELECT status s FROM queue WHERE id=?", qid)["s"] == "pending":
            note("The window was closed. If you submitted it, press 'I submitted it'." if closed else f"The form could not be filled in: {str(e)[:150]}")
        print("forms:", type(e).__name__, str(e)[:150], file=sys.stderr, flush=True)
    finally:
        OPEN.discard(qid)
        del WORKER.name


def start_fill(ctx, qid):
    row = ctx.db.one("SELECT f.fields FROM forms f JOIN queue q ON q.id=f.queue_id WHERE f.queue_id=? AND q.status='pending' AND f.state IN('ready','filled')", qid)
    if not row:
        return "This form is not ready."
    if qid in OPEN:
        return "That form is already open in a Chrome window."
    if len(OPEN) >= 4:
        return "Four forms are open already. Finish or close one first."
    threading.Thread(target=fill, args=(ctx, qid), daemon=True).start()
    return "Opening a Chrome window. Check the answers there, then press Submit yourself."
