"""Collect the licence of every library bundled in web/dist: python3 licences.py (run in web/, after npm ci)."""
import json
from pathlib import Path

BUILD_ONLY = {"vite", "@vitejs/plugin-react"}
SEPARATE = ("@carbon/", "@ibm/", "@fontsource")      # their full licences are files of their own
seen = {}


def walk(name, base):
    while not (base / "node_modules" / name / "package.json").exists():
        if base == Path("."):
            return
        base = base.parent
    p = base / "node_modules" / name
    if str(p) in seen:
        return
    seen[str(p)] = j = json.loads((p / "package.json").read_text())
    for d in j.get("dependencies", {}):
        walk(d, p)


for n in json.loads(Path("package.json").read_text())["dependencies"]:
    if n not in BUILD_ONLY:
        walk(n, Path("."))
groups = {}
for p, j in seen.items():
    if not j["name"].startswith(SEPARATE):
        text = next(f for f in sorted(Path(p).iterdir()) if f.name.lower().startswith(("licen", "copying"))).read_text().strip()
        groups.setdefault(text, set()).add(f"{j['name']} {j['version']} ({j.get('license')})")
out = "\n\n\n".join("\n".join(sorted(names)) + "\n" + "-" * 60 + "\n" + text for text, names in sorted(groups.items(), key=lambda g: min(g[1])))
Path("public/licences/libraries.txt").write_text("Libraries bundled in the Night Shift web app, with their licences.\n\n" + out + "\n")
print(len(seen), "libraries")
