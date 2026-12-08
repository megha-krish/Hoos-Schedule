"""python scripts/check_data.py data/real    Finds data-entry mistakes."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tts.data import WalkTimes, load_sections  # noqa: E402
from tts.rules import validate  # noqa: E402


def main(folder):
    problems = []
    sections = load_sections(os.path.join(folder, "sections.csv"))
    buildings = sorted({m.building for o in sections.values() for s in o for m in s.meetings})
    walk_path = os.path.join(folder, "walk_times.csv")
    if os.path.exists(walk_path):
        walk = WalkTimes.load(walk_path)
        for i, a in enumerate(buildings):
            for b in buildings[i + 1:]:
                try:
                    walk.get(a, b)
                except KeyError as err:
                    problems.append(str(err))
    else:
        problems.append("walk_times.csv not built yet")
    counts, ids = {}, set()
    req_path = os.path.join(folder, "requests.jsonl")
    if os.path.exists(req_path):
        with open(req_path) as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                    validate(item["gold"])
                    assert item["split"] in ("dev", "test"), "split must be dev or test"
                    assert item["id"] not in ids, "duplicate id"
                    unknown = [c for c in item["courses"] if c not in sections]
                    assert not unknown, f"unknown courses {unknown}"
                    ids.add(item["id"])
                    counts[item["split"]] = counts.get(item["split"], 0) + 1
                except Exception as err:
                    problems.append(f"requests.jsonl line {n}: {err!r}")
    print(f"{len(sections)} courses, {sum(map(len, sections.values()))} sections, "
          f"{len(buildings)} buildings, requests: {counts}")
    print("\n".join(problems) or "No problems found.")


if __name__ == "__main__":
    main(sys.argv[1])
