"""Gmail over IMAP (read only) and SMTP (messages you approved, and your own daily brief)."""
import email, html, imaplib, os, re, smtplib
from email import policy
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr
from pathlib import Path

from .core import ROOT, Skip


class NotSent(Exception):
    """Definitely not sent: safe to try again."""


class Mail:
    def creds(self):
        a, p = os.environ.get("GMAIL_ADDRESS"), os.environ.get("GMAIL_APP_PASSWORD")
        if not a or not p:
            raise Skip("Waiting for GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env")
        return a, p.replace(" ", "")

    def search(self, query, limit=25):
        """Return recent messages matching a Gmail search, without marking them read."""
        user, pw = self.creds()
        out = []
        with imaplib.IMAP4_SSL("imap.gmail.com", timeout=30) as c:
            c.login(user, pw)
            c.select("INBOX", readonly=True)
            _, data = c.uid("SEARCH", "X-GM-RAW", '"' + query.replace('"', "") + '"')
            for uid in (data[0] or b"").split()[-limit:]:
                _, parts = c.uid("FETCH", uid, "(BODY.PEEK[])")
                raw = next((p[1] for p in parts if isinstance(p, tuple)), None)
                if raw:
                    out.append(self.parse(raw))
        return out

    @staticmethod
    def parse(raw):
        m = email.message_from_bytes(raw, policy=policy.default)
        part = m.get_body(("html", "plain"))
        body = part.get_content() if part else ""
        if part and part.get_content_type() == "text/html":
            body = re.sub(r"(?is)<(style|script).*?</\1>", "", body)
            body = re.sub(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", r" \2 [\1] ", body)
            body = re.sub(r"(?s)<[^>]+>", " ", body)
            body = html.unescape(body)
        body = re.sub(r"[\u034f\u200b-\u200f\ufeff\u00ad]", "", body)
        return {"id": str(m["Message-ID"] or ""), "from": parseaddr(str(m["From"] or ""))[1].lower(),
                "subject": str(m["Subject"] or ""), "text": re.sub(r"\s+", " ", body).strip()}

    def send_self(self, subject, body):
        """The daily brief. It can only go to your own address."""
        user, _ = self.creds()
        return self.send(user, subject, body)

    def send(self, to, subject, body, resume="", reply_to=""):
        user, pw = self.creds()
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = user, to, subject
        m["Message-ID"] = make_msgid(domain="harness.local")
        if reply_to:
            m["In-Reply-To"] = m["References"] = reply_to
        m.set_content(body)
        if resume:
            f = Path(resume) if Path(resume).is_absolute() else ROOT / resume
            if not f.exists():
                raise NotSent(f"Resume not found: {resume}")
            m.add_attachment(f.read_bytes(), maintype="application", subtype="pdf", filename=f.name)
        try:
            s = smtplib.SMTP_SSL("smtp.gmail.com", timeout=30)
            s.login(user, pw)
        except Exception as e:
            raise NotSent(f"Could not sign in to Gmail: {e}") from e
        try:
            s.send_message(m)   # an error from here on may still have delivered
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as e:
            raise NotSent(f"Gmail refused the message: {e}") from e
        try:
            s.quit()
        except Exception:
            pass
        return m["Message-ID"]
