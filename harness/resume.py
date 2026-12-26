"""Tailored resumes and the ATS score.

Every sentence comes from resume.yaml unchanged. Tailoring moves the most relevant
skills and projects up, and uses the job's own wording for skills you already have.

There is no official ATS score: each employer's system differs. This one is
  80 points: share of the job's named skills found word for word in the PDF
             (required skills count double)
  20 points: the PDF's text can be read back: contact details, headings, one page
It is measured on the finished PDF, never estimated by an AI."""
import json, os, re
from html import escape
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Table

from .core import ROOT

HEADINGS = ["Summary", "Education", "Technical Skills", "Experience", "Projects", "Research", "Achievements & Open Source"]


FONTS = [   # embedded in the PDF, so it looks the same everywhere: Mac, then Linux
    ("/System/Library/Fonts/Supplemental/Times New Roman.ttf", "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"),
]


def fonts():
    for plain, bold in FONTS:
        if Path(plain).exists() and Path(bold).exists():
            if "Resume" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("Resume", plain))
                pdfmetrics.registerFont(TTFont("Resume-Bold", bold))
                pdfmetrics.registerFontFamily("Resume", normal="Resume", bold="Resume-Bold", italic="Resume", boldItalic="Resume-Bold")
            return "Resume", "Resume-Bold"
    return "Times-Roman", "Times-Bold"


def words(s):
    """Lower-case words, keeping C++, C# and Node.js distinct and ignoring plurals."""
    out = []
    for w in re.findall(r"[a-z0-9+#.&]+", (s or "").lower()):
        w = w.strip(".")
        if w:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and "." not in w else w)
    return f" {' '.join(out)} "


def has(text_words, phrase):
    w = words(phrase)
    return bool(w.strip()) and w in text_words


def real_keywords(answer, description):
    """Keep only keywords that truly appear in the job post."""
    text, seen, out = words(description), set(), {}
    for level in ("required", "preferred"):
        out[level] = []
        listed = [str(k) for k in answer.get(level) or []]
        for k in [part for k in listed for part in ([k] if k.lower() == "ci/cd" else k.split("/"))]:
            k = " ".join(k.split())
            if 0 < len(k) <= 40 and words(k) not in seen and has(text, k):
                seen.add(words(k))
                out[level].append(k)
    return out


def tailor(master, keywords):
    """Return a copy of the resume ordered for this job."""
    want = keywords["required"] + keywords["preferred"]
    hits = lambda s: sum(has(words(s), k) for k in want)
    skills = {row: list(items) for row, items in master["skills"].items()}
    for x in master.get("extra_skills") or []:
        if x.get("ok"):
            skills[x["row"]].append(x["text"])
    everything = words(" , ".join(text_of(master, skills)))
    for k in want:
        if has(everything, k):
            continue
        group = next((g for g in master["same"] if any(words(k) == words(x) for x in g)), [])
        for items in skills.values():
            at = next((i for i, s in enumerate(items) if any(has(words(s), x) for x in group)), None)
            if at is not None:
                items.insert(at + 1, k)   # same skill, the job's wording
                break
    for row in skills:
        skills[row].sort(key=lambda s: -hits(s))
    r = dict(master)
    r["skills"] = dict(sorted(skills.items(), key=lambda kv: -sum(hits(s) for s in kv[1])))
    r["headline"] = sorted(master["headline"], key=lambda s: -hits(s))
    r["projects"] = sorted(master["projects"], key=lambda p: -hits(p["left"] + " " + " ".join(p["bullets"])))
    r["more_projects"] = sorted(master["more_projects"], key=lambda s: -hits(s))
    return r


def text_of(r, skills):
    yield from r["headline"]
    yield r["summary"]
    for items in skills.values():
        yield from items
    for part in ("experience", "projects", "research"):
        for x in r[part]:
            yield x["left"]
            yield from x["bullets"]
    yield from r["more_projects"]
    yield from r["achievements"]


def evidence(master, keywords):
    """For each skill the job names, the line of your resume that shows it, or None.
    Work and projects come before the skills list, because they prove more."""
    rows = [(x["left"].split(" | ")[0], b) for part in ("experience", "projects", "research") for x in master[part] for b in x["bullets"]]
    rows += [("Project", s) for s in master["more_projects"]] + [("Achievement", s) for s in master["achievements"]]
    extra = [x for x in master.get("extra_skills") or [] if x.get("ok")]
    rows += [("Skills", ", ".join([*items, *(x["text"] for x in extra if x["row"] == row)])) for row, items in master["skills"].items()]
    text, asks, used = [words(where + " , " + line) for where, line in rows], [], []
    for level in ("required", "preferred"):
        for k in keywords.get(level) or []:
            group = [k, *next((g for g in master["same"] if any(words(k) == words(x) for x in g)), [])]
            at = next((i for i, t in enumerate(text) if any(has(t, x) for x in group)), None)
            if at is not None and at not in used:
                used.append(at)
            asks.append({"text": k, "required": level == "required", "line": used.index(at) if at is not None else None})
    return {"asks": asks, "lines": [{"where": rows[i][0], "text": rows[i][1]} for i in used]}


def render(r, path):
    """Write a one-page, single-column PDF with real text, which is what ATS software reads best."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    for size in (10, 9.7, 9.4, 9.1, 8.8, 8.5):
        doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=30, bottomMargin=28,
                                title=f"{r['name'].title()} Resume", author=r["name"].title())
        doc.build(story(r, size, doc.width - 12))
        if doc.page == 1:
            break
    return path


def contact(r):
    """Your email comes from .env, so it is never stored in the project files."""
    mail = os.environ.get("GMAIL_ADDRESS", "")
    return [c.replace("{email}", mail) if mail else c.replace(" | {email}", "") for c in r["contact"]]


def build(master, keywords, path):
    """Write the PDF, remember its keywords, and return the queue columns for it."""
    render(tailor(master, keywords), path)
    Path(path).with_name("keywords.json").write_text(json.dumps(keywords))
    ats, gaps, problems = score(path, keywords)
    notes = []
    if ats is None:
        notes.append("The post names too few skills to score. Open it and check the full description")
    if gaps:
        notes.append("Not on your resume: " + ", ".join(gaps[:12]) + ". Add only what is true in resume.yaml")
    if h := hint(master, gaps):
        notes.append("On an older resume, confirm in resume.yaml: " + ", ".join(h))
    if not os.environ.get("GMAIL_ADDRESS"):
        notes.append("No email on this PDF yet: run python run.py setup")
    return {"resume": str(path), "ats": ats, "gaps": ". ".join(notes + problems)}


def locate(saved):
    """A saved PDF's path, also after the project has moved to another folder or server."""
    p = Path(saved)
    return p if p.exists() else ROOT / "data" / "resumes" / p.parent.name / p.name


def rebuild(ctx):
    """Remake every waiting application's PDF after you edit resume.yaml or run setup."""
    n = 0
    for q in ctx.db.q("SELECT id, resume FROM queue WHERE kind='application' AND status='pending' AND resume<>''"):
        pdf = locate(q["resume"])
        saved = pdf.with_name("keywords.json")
        if saved.exists():
            c = build(ctx.resume, json.loads(saved.read_text()), pdf)
            n += ctx.db.run("UPDATE queue SET ats=?, gaps=? WHERE id=?", c["ats"], c["gaps"], q["id"])
    return n


def story(r, size, width):
    navy, lead = HexColor("#1f3864"), size * 1.17
    plain, bold = fonts()
    base = ParagraphStyle("b", fontName=plain, fontSize=size, leading=lead)
    mid = ParagraphStyle("m", parent=base, alignment=TA_CENTER)
    top = ParagraphStyle("t", parent=mid, fontName=bold, fontSize=size * 1.7, leading=size * 2.1, textColor=navy)
    head = ParagraphStyle("h", parent=base, fontName=bold, fontSize=size * 1.18, leading=size * 1.45, textColor=navy, spaceBefore=2.5)
    right = ParagraphStyle("r", parent=base, alignment=2, fontName=bold)
    dot = ParagraphStyle("d", parent=base, leftIndent=11, bulletIndent=0)
    out = [Paragraph(escape(r["name"]), top), Paragraph(escape(" | ".join(r["headline"])), mid)]
    out += [Paragraph(escape(c), mid) for c in contact(r)]

    def section(name):
        out.extend([Paragraph(escape(name), head), HRFlowable(width="100%", thickness=0.8, color=navy, spaceBefore=0, spaceAfter=1.5)])

    def entry(x):
        if x.get("right"):
            t = Table([[Paragraph(f"<b>{escape(x['left'])}</b>", base), Paragraph(escape(str(x["right"])), right)]], colWidths=[width - 92, 92])
            t.setStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")])
            out.append(t)
        else:
            out.append(Paragraph(f"<b>{escape(x['left'])}</b>", base))
        out.extend(Paragraph(escape(b), dot, bulletText="-") for b in x.get("bullets", []))

    section("Summary"); out.append(Paragraph(escape(r["summary"]), base))
    section("Education"); [entry(x) for x in r["education"]]
    section("Technical Skills")
    out += [Paragraph(f"<b>{escape(k)}:</b> {escape(', '.join(v))}", base) for k, v in r["skills"].items()]
    section("Experience"); [entry(x) for x in r["experience"]]
    section("Projects"); [entry(x) for x in r["projects"]]
    entry({"left": "More AI Projects", "bullets": r["more_projects"]})
    section("Research"); [entry(x) for x in r["research"]]
    section("Achievements & Open Source")
    out += [Paragraph(escape(a), dot, bulletText="-") for a in r["achievements"]]
    return out


def score(path, keywords):
    """Read the PDF back and return (score or None, missing skills, format problems)."""
    pdf = PdfReader(str(path))
    raw = "\n".join(p.extract_text() for p in pdf.pages)
    text = words(raw)
    problems = [] if re.search(r"[\w.+-]+@[\w-]+\.\w+", raw) and re.search(r"\+?\d[\d ]{8,}", raw) else ["contact details missing"]
    problems += [f"heading {h} unreadable" for h in HEADINGS if not has(text, h)]
    problems += ["longer than one page"] if len(pdf.pages) > 1 else []
    weight = [(k, 2) for k in keywords["required"]] + [(k, 1) for k in keywords["preferred"]]
    missing = [k for k, _ in weight if not has(text, k)]
    if len(weight) < 4:
        return None, missing, problems   # the post names too few skills for a score to mean anything
    covered = sum(w for k, w in weight if k not in missing) / sum(w for _, w in weight)
    return int(80 * covered + max(0, 20 - 5 * len(problems))), missing, problems


def hint(master, missing):
    """Missing skills that an older resume listed, so you can confirm them."""
    return [x["text"] for x in master.get("extra_skills") or [] if not x.get("ok") and any(words(x["text"]) == words(k) for k in missing)]
