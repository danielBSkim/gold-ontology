"""The trader's desk. Starts a small server that only this computer can reach, and opens its window.

    py desk.py              open the desk
    py desk.py --demo       open it with made-up practice prices, kept apart from your real ones
    py desk.py --no-window  only start the server
"""
import argparse
import json
import mimetypes
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

VERSION = "1.2.1"
HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--demo", action="store_true")
ap.add_argument("--no-window", action="store_true")
ap.add_argument("--port", type=int)
ARGS = ap.parse_args()
if ARGS.demo:
    os.environ["DESK_DATA"] = str(HERE / "data-practice")
PORT = ARGS.port or (8766 if ARGS.demo else 8765)
if sys.stdout is None:                             # started without a console
    sys.stdout = sys.stderr = open(os.devnull, "w")

import engine as E      # noqa: E402
import live             # noqa: E402
import news             # noqa: E402
import runs             # noqa: E402
import store            # noqa: E402

TOKEN = secrets.token_urlsafe(24)
_quiet = [0]                                       # minutes since the window last spoke


def state(_):
    led = store.read("ledger.json", {})
    return dict(version=VERSION, demo=ARGS.demo,
                markets={k: dict(name=v["name"], digits=v["digits"], symbol=v.get("symbol") or v["names"][0], mine=k.startswith("x_"),
                                 costs={q: v.get(q) for q in ("commission", "min_spread", "swap_long", "swap_short", "swap_mode")})
                         for k, v in store.markets().items()},
                coverage=store.read("coverage.json", {}), tfs=list(E.TF),
                inds=[dict(id=k, name=v[0], n=v[1], d=v[2]) for k, v in E.IND.items()], ops=E.OPS,
                presets=json.loads((HERE / "presets.json").read_text(encoding="utf-8")),
                strategies=store.read("strategies.json", {}),
                tries={k: dict(tries=len(v["tries"]), opened=v["opened"]) for k, v in led.items()},
                results=sorted(store.read("results.json", {}).values(), key=lambda r: -r["made"]),
                research=json.loads((HERE / "research.json").read_text(encoding="utf-8")), notes=store.read("notes.json", []),
                feeds=news.feeds(), topics={k: dict(name=v[0], markets=v[2], why=v[3]) for k, v in news.TOPICS.items()},
                repo=store.REPO.exists(), folder=str(HERE))


def bars(q):
    m, tf = q.get("m"), q.get("tf")
    if m not in store.markets() or tf not in E.TF:
        raise E.RuleError("Pick a market and a timeframe.")
    n, end = min(int(q.get("n") or 1500), 6000), q.get("end")
    b, src = None, "live"
    if not end:
        mt = live.mt5()
        sym = mt and live.symbol(mt, m)
        if sym:
            r = live.rates(mt, sym, tf, 0, n)
            if r is not None and len(r):
                b = live.to_bars(r, mt.symbol_info(sym).point)
    if b is None:
        b, src = store.history(m, tf, int(end) if end else None, n), "stored"
    if b is None:
        return dict(src="none", rows=[], lines={})
    S, lines = E.Signals(b), {}
    for x in [x for x in (q.get("lines") or "").split(",") if x][:8]:
        k, _, ln = x.partition(":")
        if k in E.IND:
            v = S.ind(dict(ind=k, n=int(ln or 0)))
            lines[x] = [None if y != y else round(float(y), 6) for y in v]
    rows = [[int(b.t[i]), *(round(float(z[i]), 6) for z in (b.o, b.h, b.l, b.c))] for i in range(len(b))]
    return dict(src=src, rows=rows, lines=lines)


def save_strategy(q):
    spec = E.check(q.get("spec"))
    sid = str(q.get("id") or "") or secrets.token_hex(6)
    with store.LOCK:
        a = store.read("strategies.json", {})
        a[sid] = dict(id=sid, spec=spec, test=q.get("test") if isinstance(q.get("test"), dict) else None, saved=int(time.time()))
        store.write("strategies.json", a)
    return a[sid]


def drop_strategy(q):
    with store.LOCK:
        a = store.read("strategies.json", {})
        x = a.pop(str(q.get("id")), None)
        if x:
            store.write(f"trash/strategy-{x['id']}.json", x)
            store.write("strategies.json", a)
    return {}


def job(fn, label):
    return lambda q: dict(job=runs.start(label, fn, None, q.get("id"))["id"])


def test(q):
    r = runs.request(q)
    return dict(job=runs.start("Backtest", runs.do_test, r)["id"], strategy=r["strategy"])


def update(q):
    keys = [k for k in (q.get("markets") or list(store.markets())) if k in store.markets()]
    if ARGS.demo:
        raise E.RuleError("Practice mode keeps its own made-up prices.")
    return dict(job=runs.start("Prices", lambda say: dict(lines=live.update(keys, say)))["id"])


def stop(q):
    if q.get("id") in runs.JOBS:
        runs.JOBS[q["id"]]["stop"] = True
    return {}


def notes(q):
    v = q.get("notes")
    if not isinstance(v, list) or len(json.dumps(v)) > 5_000_000:
        raise E.RuleError("Those notes can't be saved.")
    store.write("notes.json", v)
    return {}


def feeds(q):
    v = [[str(a)[:40].strip(), str(b).strip()] for a, b in q.get("feeds") or []]
    if any(not a or not b.startswith(("https://", "http://")) for a, b in v):
        raise E.RuleError("Each news source needs a name and an address that starts with https://")
    store.write("feeds.json", v)
    store.write("feeds_added.json", True)
    return {}


GET = {"state": state, "bars": bars, "live": lambda q: live.snapshot(), "bots": lambda q: live.bots(),
       "calendar": lambda q: live.calendar(), "record": lambda q: json.loads((HERE / "record.json").read_text(encoding="utf-8")),
       "news": lambda q: news.refresh(bool(q.get("force"))), "result": lambda q: runs.load(q.get("id")),
       "job": lambda q: runs.JOBS.get(q.get("id")) or dict(done=True, error="That test is no longer running.")}
POST = {"test": test, "unseen": job(runs.do_unseen, "Unseen years"), "luck": job(runs.do_luck, "Luck check"),
        "nudge": job(runs.do_nudge, "Nudge check"), "stop": stop, "check": lambda q: E.check(q.get("spec")),
        "strategy": save_strategy, "strategy-delete": drop_strategy, "result-delete": lambda q: runs.remove(q.get("id")) or {},
        "notes": notes, "feeds": feeds, "update": update, "market": lambda q: dict(id=store.add_market(str(q.get("symbol")), str(q.get("name") or "")))}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, separators=(",", ":")).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                     ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
                     ("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                                 "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self, post):
        _quiet[0] = 0
        # only this computer's own window may talk to the desk, never another web page
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            return self.send(403, {"error": "Not allowed."})
        u = urlsplit(self.path)
        if u.path == "/hello" and not post:
            return self.send(200, {"desk": VERSION})
        if u.path.startswith("/api/"):
            if not secrets.compare_digest(self.headers.get("X-Desk") or "", TOKEN):
                return self.send(403, {"error": "The desk was restarted. Reload this window.", "reload": True})
            fn = (POST if post else GET).get(u.path[5:])
            if not fn:
                return self.send(404, {"error": "No such thing."})
            try:
                if post:
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > 6_000_000:
                        self.close_connection = True
                        return self.send(413, {"error": "That's too big."})
                    q = json.loads(self.rfile.read(n) or b"{}")
                    if not isinstance(q, dict):
                        raise E.RuleError("That request doesn't make sense.")
                else:
                    q = {k: v[0] for k, v in parse_qs(u.query).items()}
                return self.send(200, fn(q))
            except E.RuleError as e:
                return self.send(400, {"error": str(e)})
            except (BrokenPipeError, ConnectionError):
                return None
            except Exception as e:
                with open(store.path("desk.log"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
                return self.send(500, {"error": f"Something went wrong: {type(e).__name__}: {e}"})
        if post:
            return self.send(404, {"error": "No such thing."})
        name = u.path.lstrip("/") or "index.html"
        f = (HERE / "web" / name).resolve()
        if (HERE / "web").resolve() not in f.parents or not f.is_file():
            return self.send(404, b"Not found", "text/plain")
        body = f.read_bytes()
        if name == "index.html":
            body = body.replace(b"%TOKEN%", TOKEN.encode())
        kind = {".js": "text/javascript", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json"}.get(f.suffix) or mimetypes.guess_type(name)[0]
        return self.send(200, body, (kind or "application/octet-stream") + ("; charset=utf-8" if f.suffix in (".html", ".js", ".css") else ""))

    def do_GET(self):
        self.handle_any(False)

    def do_POST(self):
        self.handle_any(True)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"          # on Windows this would let two desks share a port


def open_window():
    url = f"http://127.0.0.1:{PORT}/"
    for f in (shutil.which("msedge"), *(Path(os.environ.get(v, "")) / "Microsoft/Edge/Application/msedge.exe" for v in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")),
              shutil.which("chrome"), *(Path(os.environ.get(v, "")) / "Google/Chrome/Application/chrome.exe" for v in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"))):
        if f and Path(f).is_file():
            subprocess.Popen([str(f), f"--app={url}", "--window-size=1500,950"])
            return
    webbrowser.open(url)


def already_open():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/hello", timeout=2) as r:
            return "desk" in json.load(r)
    except Exception:
        return False


def main():
    if already_open():
        if not ARGS.no_window:
            open_window()
        return
    if ARGS.demo:
        import practice
        practice.make()
    srv = Server(("127.0.0.1", PORT), Handler)

    def watch():                                   # close by itself 15 minutes after the window does
        while _quiet[0] < 15 or any(not j["done"] for j in runs.JOBS.values()):
            time.sleep(60)
            _quiet[0] += 1
        srv.shutdown()
    if not ARGS.no_window:
        threading.Thread(target=watch, daemon=True).start()
        threading.Timer(.4, open_window).start()
    print(f"The trader's desk is open at http://127.0.0.1:{PORT}/ (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        with open(store.path("desk.log"), "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
        raise
