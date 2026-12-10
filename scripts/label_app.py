"""Request-writing helper. Run:  python3 scripts/label_app.py   then open http://127.0.0.1:8001

You type the request and tick the rules it contains. The page writes a correct line into
data/real/requests.jsonl (dev) or data/real/test.jsonl (test). It never shows parser output,
so writing test requests here keeps the test fair.
"""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tts.catalog import companions, is_companion, pairing_problems  # noqa: E402
from tts.checker import brute_force_feasible  # noqa: E402
from tts.data import WalkTimes, load_sections, pick_domains  # noqa: E402
from tts.rules import validate  # noqa: E402

FILES = {"dev": "requests.jsonl", "test": "test.jsonl"}
PREFIX = {"dev": "d", "test": "t"}
CAP = 200_000


def read_lines(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def feasible(state, item):
    try:
        gold = validate(item["gold"])
        return brute_force_feasible(pick_domains(state["sections"], item["courses"]),
                                    gold["rules"], state["walk"], cap=CAP)
    except (ValueError, KeyError):
        return None


def build_entry(state, split, payload):
    """Validate one submission. Returns (entry, error)."""
    if split not in FILES:
        return None, "split must be dev or test"
    request = (payload.get("request") or "").strip()
    if not request:
        return None, "Type the request first."
    courses = payload.get("courses") or []
    if not courses:
        return None, "Pick at least one course."
    unknown = [c for c in courses if c not in state["sections"]]
    if unknown:
        return None, f"Unknown courses: {unknown}"
    problems = pairing_problems(courses, state["sections"])
    if problems:
        return None, " ".join(problems)
    try:
        gold = validate({"rules": payload.get("rules", []), "preferences": payload.get("preferences", [])})
    except ValueError as err:
        return None, f"Rule problem: {err}"
    path = os.path.join(state["data"], FILES[split])
    used = [int(i["id"][1:]) for i in read_lines(path) if i["id"][:1] == PREFIX[split] and i["id"][1:].isdigit()]
    if not gold["rules"] and not gold["preferences"] and not payload.get("empty_ok"):
        return None, ("No rules were added. Click '+ Add a rule' and set one for this request, "
                      "or tick 'This request has no rules' if that is really the answer key.")
    entry = {"id": f"{PREFIX[split]}{max(used, default=0) + 1:02d}", "split": split,
             "courses": courses, "request": request, "gold": gold}
    return entry, None


def summary(state, split):
    path = os.path.join(state["data"], FILES[split])
    items = read_lines(path)
    flags = [feasible(state, i) for i in items]
    return {"count": len(items), "feasible": flags.count(True), "impossible": flags.count(False),
                "recent": [{"id": i["id"], "request": i["request"], "feasible": f,
                        "rules": json.dumps(i["gold"]["rules"]) + (" +prefs " + ",".join(i["gold"]["preferences"]) if i["gold"]["preferences"] else "")}
                       for i, f in list(zip(items, flags))[-6:]]}


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def send(self, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                with open(os.path.join(ROOT, "ui", "label.html"), "rb") as f:
                    self.send(f.read(), "text/html; charset=utf-8")
            elif self.path == "/api/info":
                names = sorted(state["sections"])
                self.send({"courses": [{"id": c, "companions": [] if is_companion(c) else companions(c, state["sections"])}
                                       for c in names if not is_companion(c)],
                           "files": FILES, "dev": summary(state, "dev"), "test": summary(state, "test")})
            else:
                self.send({"error": "not found"})

        def do_POST(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                split = body.get("split")
                if self.path == "/api/save":
                    entry, err = build_entry(state, split, body)
                    if err:
                        return self.send({"error": err})
                    path = os.path.join(state["data"], FILES[split])
                    needs_break = os.path.exists(path) and os.path.getsize(path) and \
                        not open(path, "rb").read().endswith(b"\n")
                    with open(path, "a") as f:
                        f.write(("\n" if needs_break else "") + json.dumps(entry) + "\n")
                    self.send({"saved": entry["id"], "feasible": feasible(state, entry), split: summary(state, split)})
                elif self.path == "/api/undo":
                    path = os.path.join(state["data"], FILES[split])
                    lines = [l for l in open(path).read().splitlines() if l.strip()] if os.path.exists(path) else []
                    if lines:
                        with open(path, "w") as f:
                            f.write("".join(l + "\n" for l in lines[:-1]))
                    self.send({"undone": bool(lines), split: summary(state, split)})
                else:
                    self.send({"error": "not found"})
            except Exception as err:
                self.send({"error": f"{type(err).__name__}: {err}"})

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/real")
    ap.add_argument("--port", type=int, default=8001)
    args = ap.parse_args()
    state = {"data": args.data, "sections": load_sections(os.path.join(args.data, "sections.csv")),
             "walk": WalkTimes.load(os.path.join(args.data, "walk_times.csv"))}
    print(f"Open http://127.0.0.1:{args.port}   (writing to {args.data})")
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state)).serve_forever()


if __name__ == "__main__":
    main()
