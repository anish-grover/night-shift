#!/bin/sh
# Move the harness to a Linux server that has Docker: ./deploy.sh you@your-server
# Run it again after changing settings. The server keeps its own data after the first time.
set -eu
[ $# -eq 1 ] || { echo "Usage: ./deploy.sh you@your-server"; exit 1; }
cd "$(dirname "$0")"
grep -q '^ANTHROPIC_API_KEY=.' .env 2>/dev/null || { echo "Add ANTHROPIC_API_KEY to .env first: a server cannot use your Claude Code login."; exit 1; }
for f in config.yaml profile.yaml resume.yaml; do [ -f "$f" ] || { echo "Make $f first: see Install in the README."; exit 1; }; done
grep -q '^TZ=.' .env || echo "Tip: add a line like TZ=Europe/London to .env, or the server uses UTC for your briefs."
ssh "$1" 'docker compose version >/dev/null && mkdir -p night-shift/data && chmod 700 night-shift'
rsync -az --exclude .venv --exclude node_modules --exclude data --exclude __pycache__ --exclude .pytest_cache ./ "$1:night-shift/"
if ssh "$1" 'test ! -e night-shift/data/harness.db'; then
  .venv/bin/python run.py service off      # one copy at a time, so nothing is drafted or emailed twice
  tmp=$(mktemp -d)
  .venv/bin/python -c 'import sqlite3,sys; a=sqlite3.connect("data/harness.db"); b=sqlite3.connect(sys.argv[1]); a.backup(b); b.close()' "$tmp/harness.db"
  scp -q "$tmp/harness.db" "$1:night-shift/data/harness.db"
  rm -r "$tmp"
  [ ! -d data/resumes ] || rsync -az data/resumes "$1:night-shift/data/"
fi
ssh "$1" 'cd night-shift && docker compose up -d --build && docker compose exec -T harness python run.py resumes'
echo "Running. To open the dashboard: ssh -L 8080:localhost:8080 $1  then http://localhost:8080"
