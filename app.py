"""Web UI. python app.py --data data/toy   then open http://127.0.0.1:8000"""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tts.conflicts import explain
from tts.data import DAYS, WalkTimes, load_sections, pick_domains
from tts.keyword_parser import keyword_parse
from tts.llm import make_llm
from tts.parser import parse_request
from tts.rules import describe
from tts.solver import best_schedule
from tts.prereqs import check, load_prereqs, options

HERE = os.path.dirname(os.path.abspath(__file__))


def plan(sections, walk, courses, request, llm):
    if not courses:
        return {"error": "Pick at least one course."}
    domains = pick_domains(sections, courses)
    parsed = parse_request(request, llm) if llm else keyword_parse(request)
    if parsed is None:
        return {"error": "Could not understand that request. Try rewording it."}
    out = {"understood": [describe(r) for r in parsed["rules"]],
           "preferences": [p.replace("_", " ") for p in parsed["preferences"]],
           "parser": llm.name if llm else "keyword (offline)"}
    schedule = best_schedule(domains, parsed, walk)
    if not schedule:
        out["conflict"] = explain(domains, parsed["rules"], walk)["text"]
        return out
    meetings = sorted(
        ((DAYS.index(m.day), m.start, m.end, m.building, c, s.section, s.prof)
         for c, s in schedule.items() for m in s.meetings))
    out["meetings"], previous = [], None
    for day, start, end, building, course, section, prof in meetings:
        item = {"day": day, "start": start, "end": end, "building": building,
                "course": course, "section": section, "prof": prof}
        if previous and previous["day"] == day:
            item["walk"] = walk.get(previous["building"], building)
            item["gap"] = start - previous["end"]
        out["meetings"].append(item)
        previous = item
    return out

def make_handler(sections, walk, llm, demo, prereqs):
    class Handler(BaseHTTPRequestHandler):
        def send(self, status, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                with open(os.path.join(HERE, "ui", "index.html"), "rb") as f:
                    self.send(200, f.read(), "text/html; charset=utf-8")
            elif self.path == "/api/courses":
                self.send(200, {"courses": sorted(sections), "demo": demo, "completable": options(sections, prereqs)})
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/plan" or self.headers.get("Content-Type") != "application/json":
                return self.send(404, {"error": "not found"})
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                out = plan(sections, walk, body["courses"], body["request"], llm)
                if prereqs and body["courses"]:
                    out["warnings"], out["unchecked"] = check(
                        body["courses"], body.get("completed", []), prereqs)
                self.send(200, out)
            except Exception as err:   # show the reason in the page instead of hanging
                self.send(200, {"error": f"{type(err).__name__}: {err}"})

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/real")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--keyword", action="store_true", help="offline parser, no model needed")
    args = ap.parse_args()
    sections = load_sections(os.path.join(args.data, "sections.csv"))
    walk = WalkTimes.load(os.path.join(args.data, "walk_times.csv"))
    llm = None if args.keyword else make_llm()
    if llm and llm.name.startswith("gemini") and not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("Set GEMINI_API_KEY first, or run with --keyword.")
    prereqs = load_prereqs(os.path.join(args.data, "prereqs.csv"))
    demo = os.path.basename(os.path.normpath(args.data)) == "toy"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(sections, walk, llm, demo, prereqs))
    print(f"Open http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
