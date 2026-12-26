"""python run.py            start all agents and the dashboard
python run.py service on      keep it running in the background (also: off, restart, status)
python run.py new        answer a few questions and make your own settings files
python run.py import PDF turn your resume PDF into resume.yaml, using Claude once
python run.py setup      connect Gmail
python run.py gmail      connect Gmail with a Mac pop-up
python run.py check      check your setup
python run.py once NAME  run one agent now
python run.py brief      print today's brief so far (also: morning, review)
python run.py resumes    remake the waiting resumes after you edit resume.yaml
python run.py demo       look around with invented sample data (add a port to use another one)"""
import getpass, imaplib, os, plistlib, shutil, subprocess, sys, tempfile, time
from datetime import datetime
from pathlib import Path

import yaml

from harness.agents import AGENTS
from harness.agents.brief import compose, morning, review
from harness import begin, resume
from harness.core import ROOT, Ctx, load_env
from harness.dashboard import serve
from harness.supervisor import run_once, start


LABEL = "app.nightshift.agents"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOG = ROOT / "data" / "harness.log"


def service(action):
    """A macOS login service: starts when you log in and restarts after a crash."""
    if sys.platform != "darwin":
        sys.exit("On a server Docker does this: docker compose up -d --build")
    run = lambda *a: subprocess.run(["launchctl", *a], capture_output=True, text=True)
    domain = f"gui/{os.getuid()}"
    running = lambda: run("print", f"{domain}/{LABEL}").returncode == 0
    if action == "status":
        return print("Service is on" if running() else "Service is off")
    if action == "restart":
        return print("Restarted" if run("kickstart", "-k", f"{domain}/{LABEL}").returncode == 0 else "Service is off")
    if action not in ("on", "off"):
        sys.exit(__doc__)
    if running():
        run("bootout", f"{domain}/{LABEL}")
        for _ in range(40):
            if not running():
                break
            time.sleep(0.25)
    if action == "off":
        PLIST.unlink(missing_ok=True)
        return print("Service is off. Your data is kept.")
    LOG.parent.mkdir(exist_ok=True)
    PLIST.parent.mkdir(exist_ok=True)
    tools = [str(Path(p).parent) for p in [shutil.which("claude")] if p]
    PLIST.write_bytes(plistlib.dumps({
        "Label": LABEL, "ProgramArguments": [str(ROOT / ".venv" / "bin" / "python"), str(ROOT / "run.py")], "WorkingDirectory": str(ROOT),
        "EnvironmentVariables": {"PATH": ":".join(tools + ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]), "PYTHONUNBUFFERED": "1"},
        "RunAtLoad": True, "KeepAlive": True, "ThrottleInterval": 30, "StandardOutPath": str(LOG), "StandardErrorPath": str(LOG)}))
    r = run("bootstrap", domain, str(PLIST))
    if r.returncode:
        sys.exit(f"Could not start the service: {r.stderr.strip()}")
    print("Service is on. Dashboard: http://localhost:8080")


KEYS = ("ANTHROPIC_API_KEY", "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD")


def setup():
    """Ask for the keys on this computer and save them to .env, readable only by you."""
    load_env()
    keep = [x for x in (ROOT / ".env").read_text().splitlines() if x.split("=")[0] not in KEYS] if (ROOT / ".env").exists() else []
    print("Press Enter to keep or skip a value. Never type your normal Gmail password.\n"
          "Make an app password at https://myaccount.google.com/apppasswords (needs 2-step verification).")
    vals = {"ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", "")}
    for key, label, ask in (("GMAIL_ADDRESS", "Gmail address", input), ("GMAIL_APP_PASSWORD", "Gmail app password (hidden)", getpass.getpass)):
        vals[key] = ask(f"{label}: ").strip() or os.environ.get(key, "")
        os.environ[key] = vals[key]
    path = ROOT / ".env"
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write("".join(f"{x}\n" for x in keep) + "".join(f"{k}={v}\n" for k, v in vals.items()))
    path.chmod(0o600)
    ctx = Ctx.load()
    print(f"Saved. Resumes remade: {resume.rebuild(ctx)}. Checking:")
    check(ctx)
    if PLIST.exists():
        service("restart")   # so the running agents see the new keys


def gmail():
    """Ask for the app password in a Mac pop-up. It is saved only if Gmail accepts it, and never printed."""
    load_env()
    address, note = os.environ.get("GMAIL_ADDRESS", ""), ""
    if not address:
        sys.exit("Run setup first: no Gmail address is saved.")
    while True:
        text = f"{note}Paste the 16-letter Google app password for {address}.\\n\\nThis is not your normal Gmail password. It stays on this Mac."
        r = subprocess.run(["osascript", "-e", f'set r to display dialog "{text}" default answer "" with hidden answer with title "Night Shift" '
                            'buttons {"Get a password", "Cancel", "Connect"} default button "Connect" cancel button "Cancel"',
                            "-e", '(button returned of r) & linefeed & (text returned of r)'], capture_output=True, text=True)
        if r.returncode:
            return print("Cancelled. Nothing was saved.")
        button, _, typed = r.stdout.rstrip("\n").partition("\n")
        if button == "Get a password":
            subprocess.run(["open", "https://myaccount.google.com/apppasswords"])
            note = ""
            continue
        password = "".join(typed.split())
        if len(password) != 16 or not password.isalpha():
            note = "That is not an app password: it should be 16 letters.\\n\\n"
            continue
        try:
            with imaplib.IMAP4_SSL("imap.gmail.com", timeout=30) as c:
                c.login(address, password)
        except imaplib.IMAP4.error:
            note = "Google refused that password. Check that you made it in this same account.\\n\\n"
            continue
        except OSError:
            note = "Could not reach Gmail. Check your internet connection.\\n\\n"
            continue
        path = ROOT / ".env"
        keep = [x for x in path.read_text().splitlines() if not x.startswith("GMAIL_APP_PASSWORD=")] if path.exists() else []
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write("\n".join(keep + [f"GMAIL_APP_PASSWORD={password}"]) + "\n")
        path.chmod(0o600)
        if PLIST.exists():
            service("restart")
        subprocess.run(["osascript", "-e", 'display notification "Gmail is connected" with title "Night Shift"'], capture_output=True)
        return print("Gmail connected and saved.")


def check(ctx):
    print("ok      Claude, by API key" if os.environ.get("ANTHROPIC_API_KEY") else "ok      Claude, by the Claude Code login" if shutil.which("claude") else "missing Claude: sign in to Claude Code or set ANTHROPIC_API_KEY")
    for key, why in {"GMAIL_ADDRESS": "alerts, sending and replies",
                     "GMAIL_APP_PASSWORD": "alerts, sending and replies"}.items():
        print(f"{'ok     ' if os.environ.get(key) else 'missing'} {key} ({why})")
    if os.environ.get("GMAIL_APP_PASSWORD"):
        try:
            print("ok      Gmail login, alerts in the last 3 days:", len(ctx.mail.search(f"from:({' OR '.join(ctx.cfg['alert_senders'])}) newer_than:3d")))
        except Exception as e:
            print("FAILED  Gmail login:", e)
    print("Facts still hidden from the agents:")
    for f in ctx.profile["facts"]:
        if not f.get("ok"):
            print("  -", f["text"])
    run_once(ctx, "careers")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    if cmd == "setup":
        return setup()
    if cmd == "gmail":
        return gmail()
    if cmd == "new":
        return begin.new()
    if cmd == "import":
        if len(sys.argv) != 3:
            sys.exit("Give the path of your resume: python run.py import ~/Documents/resume.pdf")
        return begin.read_resume(Ctx.load(), sys.argv[2])
    if cmd != "demo":
        lacking = [f for f in ("config.yaml", "profile.yaml", "resume.yaml") if not (ROOT / f).exists()]
        if lacking:
            sys.exit(f"Still to make: {', '.join(lacking)}.\n  python run.py new                 makes config.yaml and profile.yaml\n  python run.py import resume.pdf   makes resume.yaml from your PDF")
    if cmd == "service":
        return service(sys.argv[2] if len(sys.argv) > 2 else "status")
    if cmd == "demo":
        from harness.demo import fill
        ctx, port = Ctx.load(os.path.join(tempfile.mkdtemp(), "demo.db")), int(sys.argv[2]) if len(sys.argv) > 2 else 8080
        ctx.profile, ctx.resume = (yaml.safe_load((ROOT / f"{n}.example.yaml").read_text()) for n in ("profile", "resume"))
        fill(ctx)
        print(f"Sample dashboard: http://localhost:{port}")
        return serve(ctx, port=port, sample=True).serve_forever()
    ctx = Ctx.load()
    if cmd == "check":
        return check(ctx)
    if cmd == "resumes":
        return print("Resumes remade:", resume.rebuild(ctx))
    if cmd == "brief":
        return print(compose(ctx, datetime.now()))
    if cmd in ("morning", "review"):
        return print({"morning": morning, "review": review}[cmd](ctx, datetime.now()))
    if cmd == "once" and len(sys.argv) == 3 and sys.argv[2] in AGENTS:
        return run_once(ctx, sys.argv[2])
    if cmd != "start":
        sys.exit(__doc__)
    if LOG.exists() and LOG.stat().st_size > 5_000_000:
        os.truncate(LOG, 0)
    try:
        server = serve(ctx)
    except OSError:
        sys.exit("Port 8080 is in use. The harness may already be running: http://localhost:8080")
    stop = start(ctx)
    if ctx.cfg.get("keep_awake") and shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-s", "-w", str(os.getpid())])   # ends with this process
    print("Agents running. Approve at http://localhost:8080", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        stop.set()


if __name__ == "__main__":
    main()
