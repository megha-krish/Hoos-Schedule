"""python -m tts.cli --data data/toy --courses "DEMO 101,DEMO 202" "no 8 AMs" """
import argparse
import os

from .conflicts import explain
from .data import WalkTimes, load_sections, pick_domains
from .keyword_parser import keyword_parse
from .llm import make_llm
from .parser import parse_request
from .rules import describe
from .solver import best_schedule


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--courses", required=True)
    ap.add_argument("--data", default="data/real")
    ap.add_argument("--keyword", action="store_true", help="use the offline keyword parser")
    args = ap.parse_args()
    sections = load_sections(os.path.join(args.data, "sections.csv"))
    walk = WalkTimes.load(os.path.join(args.data, "walk_times.csv"))
    domains = pick_domains(sections, [c.strip() for c in args.courses.split(",")])
    llm = None if args.keyword else make_llm()
    parsed = keyword_parse(args.request) if args.keyword else parse_request(args.request, llm)
    if parsed is None:
        raise SystemExit("Could not parse that request. Try rewording it.")
    print("Understood:", "; ".join(map(describe, parsed["rules"])) or "(no hard rules)")
    if parsed["preferences"]:
        print("Preferences:", ", ".join(parsed["preferences"]))
    schedule = best_schedule(domains, parsed, walk)
    if schedule:
        for section in schedule.values():
            print(" ", section)
    else:
        print(explain(domains, parsed["rules"], walk, llm)["text"])


if __name__ == "__main__":
    main()
