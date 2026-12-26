"""Keeps every agent running: one thread each, with its own clock and back-off."""
import random, threading, time

from .agents import AGENTS
from .core import WORKER, Skip

LOCK = threading.Lock()


def run_once(ctx, name):
    with LOCK:                       # "Run now" must not start a second copy
        if ctx.live.get(name, {}).get("running"):
            return 2
        ctx.live[name] = {"running": True, "since": time.time(), "doing": ""}
    WORKER.name, t = name, time.time()
    try:
        ctx.refresh()
        try:
            n, ok, note = AGENTS[name][0](ctx) or 0, 1, ""
        except Skip as e:
            n, ok, note = 0, 2, str(e)
        except Exception as e:
            n, ok, note = 0, 0, f"{type(e).__name__}: {e}"[:300]
        ctx.db.run("INSERT INTO runs(agent,started,ended,ok,found,note) VALUES(?,?,?,?,?,?)", name, t, time.time(), ok, n, note)
        ctx.db.run("DELETE FROM runs WHERE started<?", time.time() - 30 * 86400)
    finally:
        ctx.live[name] = {"running": False}
        del WORKER.name
    print(time.strftime("%H:%M:%S"), f"{name:9}", {1: f"ok, {n} done", 2: f"waiting: {note}", 0: f"error: {note}"}[ok], flush=True)
    return ok


def wait(stop, seconds):
    """Wait by the wall clock, so time asleep counts and overdue agents start soon after the Mac wakes."""
    due = time.time() + seconds
    while (left := due - time.time()) > 0:
        if stop.wait(min(left, 15)):
            return True
    return stop.is_set()


def loop(ctx, name, stop, delay):
    fails = 0
    while True:
        ctx.live.setdefault(name, {})["next"] = time.time() + delay
        if wait(stop, delay):
            return
        every = ctx.cfg["agents"][name]["every"] * 60
        if ctx.cfg["agents"][name].get("paused"):
            delay = 30
            continue
        try:
            fails = fails + 1 if run_once(ctx, name) == 0 else 0
        except Exception as e:      # even a database error must not end the thread
            fails += 1
            print(name, "could not record its run:", e, flush=True)
        # After errors wait longer each time, up to 6 hours.
        delay = min(every * 2 ** min(fails, 5), max(every, 6 * 3600)) * random.uniform(0.95, 1.05)


def start(ctx):
    stop = threading.Event()
    for i, name in enumerate(AGENTS):
        if name in ctx.cfg["agents"]:
            threading.Thread(target=loop, args=(ctx, name, stop, 1 + 3 * i), name=name, daemon=True).start()
    return stop
