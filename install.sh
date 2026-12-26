#!/bin/sh
# Installs Night Shift in this folder. Safe to run again: it never replaces your own files.
set -eu
cd "$(dirname "$0")"

py=""
for p in python3.13 python3.12 python3.14 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then py=$p; break; fi
done
if [ -z "$py" ]; then
  echo "Python 3.12 or newer is needed. Get it from https://www.python.org/downloads/ and run this again."
  exit 1
fi

echo "1/3  Installing into .venv with $("$py" --version)"
[ -x .venv/bin/python ] || "$py" -m venv .venv
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt

echo "2/3  Checking the other programs"
if command -v claude >/dev/null 2>&1; then echo "  ok       Claude Code"
else echo "  missing  Claude Code: https://claude.com/claude-code (or put an ANTHROPIC_API_KEY in .env)"; fi
if [ -d "/Applications/Google Chrome.app" ] || [ -d "$HOME/Applications/Google Chrome.app" ] || command -v google-chrome >/dev/null 2>&1; then echo "  ok       Google Chrome"
else echo "  missing  Google Chrome: only needed to fill in application forms"; fi

echo "3/3  Your settings"
if [ -t 0 ]; then .venv/bin/python run.py new; else echo "  Run this next: .venv/bin/python run.py new"; fi

cat <<'NEXT'

Installed. Next:
  .venv/bin/python run.py demo                      look around with invented data
  .venv/bin/python run.py import ~/path/resume.pdf  make resume.yaml from your resume
  .venv/bin/python run.py setup                     connect Gmail
  .venv/bin/python run.py                           start (or: run.py service on, to keep it on a Mac)
NEXT
