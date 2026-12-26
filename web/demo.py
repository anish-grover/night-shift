"""Save the sample data the online demo uses: python web/demo.py, from the project folder.
It reads the example files only, never your own profile, resume or database."""
import json, shutil, sys, tempfile, time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from harness import core
from harness.core import DB, LLM, Ctx
from harness.dashboard import READS, Api
from harness.demo import fill

out = ROOT / "web" / "demo"
example = lambda n: yaml.safe_load((ROOT / f"{n}.example.yaml").read_text())
with tempfile.TemporaryDirectory() as tmp:
    cfg, db = example("config"), DB(Path(tmp) / "demo.db")
    ctx = Ctx(cfg, example("profile"), db, llm=LLM(cfg, db), resume=example("resume"))
    ctx._feeds()
    fill(ctx)
    api = Api(ctx, sample=True)
    data = {name: getattr(api, name)(None) for name in READS}
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    for r in db.q("SELECT id, resume FROM queue WHERE resume<>''"):
        shutil.copy(core.ROOT / r["resume"], out / f"resume-{r['id']}.pdf")
data["at"] = time.time()
(out / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
print("Saved", ", ".join(f"{k}: {len(v)}" for k, v in data.items() if isinstance(v, list)))
