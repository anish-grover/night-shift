"""First run: ask a few questions and write your own settings files. Existing files are never replaced."""
import json, os, re, shutil
from pathlib import Path
from zoneinfo import available_timezones

import yaml
from pypdf import PdfReader

from . import core
from .core import norm

SHAPE = {"name": "", "headline": ["job title words, up to 3"], "contact": ["City | phone | {email}", "github.com/you"], "summary": "",
         "education": [{"left": "School | Degree", "right": "years"}], "skills": {"Languages": ["Python"]},
         "same": [["AI agents", "agentic AI"]], "experience": [{"left": "Role | Company", "right": "dates", "bullets": [""]}],
         "projects": [{"left": "name", "right": "year", "bullets": [""]}], "more_projects": ["one line each"],
         "research": [{"left": "", "right": "", "bullets": [""]}], "achievements": [""]}
LISTS = {"headline": str, "contact": str, "more_projects": str, "achievements": str, "education": dict, "experience": dict, "projects": dict, "research": dict, "same": list}


def local_zone():
    """This computer's time zone name, such as Europe/London."""
    link = os.path.realpath("/etc/localtime")
    return link.split("zoneinfo/")[-1] if "zoneinfo/" in link else "UTC"


def many(text):
    return [x.strip() for x in text.split(",") if x.strip()]


QUESTIONS = [   # key, question, example or default, check
    ("name", "Your full name", "", bool),
    ("study", "What you study, and when you graduate", "an undergraduate graduating in 2028", bool),
    ("university", "Your university or school", "", None),
    ("home_city", "The city you live in", "", None),
    ("home_country", "The country you live in", "", None),
    ("phone", "Phone number for application forms", "", None),
    ("github", "GitHub or portfolio link", "", None),
    ("linkedin", "LinkedIn profile link", "", None),
    ("season", "When you want the internship", "June to August 2027", bool),
    ("roles", "Roles you want, with commas between", "software engineering intern, data science intern", many),
    ("country", "Country you want to work in", "United Kingdom", bool),
    ("code", "Its two-letter code (GB, US, IN, AE, DE...)", "GB", lambda s: re.fullmatch("[A-Za-z]{2}", s)),
    ("cities", "Cities there, with commas between", "London, Manchester", many),
    ("zone", "Time zone there, such as Europe/London", local_zone(), lambda s: s in available_timezones()),
    ("remote", "Include remote internships? yes or no", "yes", lambda s: s.lower() in ("yes", "no", "y", "n")),
]


def questions(ask=input):
    out = {}
    for key, text, default, good in QUESTIONS:
        while True:
            out[key] = ask(f"{text}{f' [{default}]' if default else ''}: ").strip() or default
            if good is None or good(out[key]):
                break
            print("  That does not look right. Please try again.")
    return out


def config_text(a, example):
    """The example config with your search filled in. Its comments stay, so it is easy to edit later."""
    cities, roles = many(a["cities"]), many(a["roles"])
    skip = {"intern", "internship", "interns", "trainee", "and", "of", "in", "the", "for"}
    new = {"season": a["season"], "roles": roles, "locations": list(dict.fromkeys(cities + [a["country"]])), "allow_remote": a["remote"].lower().startswith("y"),
           "country": a["country"], "country_code": a["code"].upper(), "city": cities[0], "timezone": a["zone"], "candidate": a["study"],
           "founder_places": " or ".join(cities[:2]), "title_words": sorted({w for r in roles for w in norm(r).split()} - skip)}
    head, rest = example.split("# A starting list", 1)
    head = head.replace("in United Kingdom", f"in {a['country']}").replace("cover United Kingdom", f"cover {a['country']}")
    for key, value in new.items():
        head = re.sub(rf"(?m)^  {key}: .*?(?=\s*(?:   ?#.*)?$)", lambda m: f"  {key}: {json.dumps(value, ensure_ascii=False)}", head, count=1)
    return head + "# A starting list" + rest


def profile_text(a):
    study = a["study"][0].upper() + a["study"][1:]
    return "# Facts the agents may use on top of resume.yaml. Items with ok: false stay hidden from every agent.\n" + yaml.safe_dump({
        "name": a["name"], "github": a["github"], "linkedin": a["linkedin"], "resume_pdf": "resume/Resume.pdf",
        "form": {"phone": a["phone"], "city": a["home_city"], "country": a["home_country"], "university": a["university"]},
        "facts": [{"ok": True, "text": study}, {"ok": True, "text": f"Available for an internship: {a['season']}"}]}, sort_keys=False, allow_unicode=True, width=1000)


def save(path, text):
    """Write a private file that did not exist before."""
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(text)
    print(f"Saved {path.name}")


def new(ask=input):
    root = core.ROOT
    wanted = [n for n in ("config.yaml", "profile.yaml") if not (root / n).exists()]
    for n in ("config.yaml", "profile.yaml"):
        if n not in wanted:
            print(f"Kept your {n}")
    if wanted:
        print("\nA few questions. Press Enter to accept the answer in [brackets], or to skip one without brackets.\nYour answers stay in this folder.\n")
        a = questions(ask)
        if "config.yaml" in wanted:
            save(root / "config.yaml", config_text(a, (root / "config.example.yaml").read_text()))
        if "profile.yaml" in wanted:
            save(root / "profile.yaml", profile_text(a))


def checked(r):
    """Make sure the resume has every part the PDF maker reads, in the right shape."""
    if not isinstance(r, dict) or not r.get("name") or not isinstance(r.get("skills"), dict) or not r["skills"]:
        raise ValueError("Claude could not find a name and skills in that PDF")
    out = {"name": str(r["name"]), "summary": str(r.get("summary") or ""), "skills": {str(k): [str(x) for x in v] for k, v in r["skills"].items() if isinstance(v, list)}}
    for key, kind in LISTS.items():
        items = [x for x in r.get(key) or [] if isinstance(x, kind) and x]
        if kind is dict:
            items = [{"left": str(x.get("left") or ""), "right": str(x.get("right") or ""), **({} if key == "education" else {"bullets": [str(b) for b in x.get("bullets") or [] if b]})} for x in items]
        elif kind is list:
            items = [[str(w) for w in x] for x in items if len(x) > 1]
        out[key] = items
    order = ["name", "headline", "contact", "summary", "education", "skills", "same", "experience", "projects", "more_projects", "research", "achievements"]
    return {k: out[k] for k in order}


def unsure(r, text):
    """Lines with a word or number that is not in the PDF, so you know what to check first."""
    have = set(norm(text).split())
    lines = [r["summary"], *r["more_projects"], *r["achievements"], *(s for v in r["skills"].values() for s in v)]
    lines += [x for part in ("experience", "projects", "research") for e in r[part] for x in (e["left"], e["right"], *e["bullets"])]
    return [x for x in lines if set(norm(x).split()) - have]


def read_resume(ctx, pdf):
    """Turn your resume PDF into resume.yaml, using Claude once."""
    root, pdf = core.ROOT, Path(pdf).expanduser()
    if (root / "resume.yaml").exists():
        raise SystemExit("You already have a resume.yaml. Rename or delete it first, then run this again.")
    if not pdf.is_file():
        raise SystemExit(f"No file at {pdf}")
    text = "\n".join(p.extract_text() or "" for p in PdfReader(pdf).pages)
    if len(text.split()) < 40:
        raise SystemExit("That PDF has almost no text in it. It may be a picture. Export it from your editor as a normal PDF.")
    print("Reading your resume with Claude. This takes about a minute.")
    r = checked(ctx.llm.ask(f"""Copy this resume into JSON in exactly this shape: {json.dumps(SHAPE)}
Copy the wording as it is. Never add, improve or guess anything. Leave a part empty if the resume does not have it.
In "contact" write {{email}} in place of the email address. In "same" list groups of phrases that mean the same skill as one on the resume.
<data>{text[:30000]}</data>"""))
    save(root / "resume.yaml", "# Your resume as data, copied from your PDF. Tailored PDFs only reorder and select from this file.\n"
         + yaml.safe_dump(r, sort_keys=False, allow_unicode=True, width=1000))
    copy = root / "resume" / "Resume.pdf"
    if not copy.exists():
        copy.parent.mkdir(exist_ok=True)
        shutil.copy(pdf, copy)
    odd = unsure(r, text)
    print("\nOpen resume.yaml and read every line: applications are built from it.")
    if odd:
        print("Check these first. Some of their words were not found in your PDF:")
        print("\n".join(f"  - {x[:140]}" for x in odd[:15]))
