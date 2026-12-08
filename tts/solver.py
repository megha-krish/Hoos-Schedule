"""CSP solver: variables = courses, domains = sections.

Single-section rules prune domains up front. Pairwise constraints (overlap, walking)
are handled by AC-3, then backtracking with MRV and forward checking.
"""
from collections import deque

from .data import to_min
from .rules import BACK_TO_BACK_GAP


def allowed_alone(section, rules):
    for r in rules:
        for m in section.meetings:
            if r["type"] == "max_walk" or m.day not in r["days"]:
                continue
            if r["type"] == "day_off":
                return False
            if r["type"] == "earliest_start" and m.start < to_min(r["time"]):
                return False
            if r["type"] == "latest_end" and m.end > to_min(r["time"]):
                return False
            if r["type"] == "blocked_time" and m.start < to_min(r["end"]) and to_min(r["start"]) < m.end:
                return False
    return True


def compatible(a, b, rules, walk):
    limits = [r["minutes"] for r in rules if r["type"] == "max_walk"]
    for x in a.meetings:
        for y in b.meetings:
            if x.day != y.day:
                continue
            first, second = (x, y) if x.start <= y.start else (y, x)
            gap = second.start - first.end
            if gap < 0:
                return False
            minutes = walk.get(first.building, second.building)
            if minutes > gap:
                return False
            if gap <= BACK_TO_BACK_GAP and any(minutes > lim for lim in limits):
                return False
    return True


def ac3(domains, ok):
    queue = deque((a, b) for a in domains for b in domains if a != b)
    while queue:
        a, b = queue.popleft()
        keep = [x for x in domains[a] if any(ok(x, y) for y in domains[b])]
        if len(keep) < len(domains[a]):
            domains[a] = keep
            if not keep:
                return False
            queue.extend((c, a) for c in domains if c not in (a, b))
    return True


def solve(domains, rules, walk, limit=20000):
    """Return up to `limit` valid schedules, each a {course: Section} dict."""
    domains = {c: [s for s in d if allowed_alone(s, rules)] for c, d in domains.items()}
    if any(not d for d in domains.values()):
        return []

    def ok(a, b):
        return compatible(a, b, rules, walk)

    if not ac3(domains, ok):
        return []
    found = []

    def backtrack(assigned, remaining):
        if len(found) >= limit:
            return
        if not remaining:
            found.append(dict(assigned))
            return
        course = min(remaining, key=lambda c: len(remaining[c]))  # MRV
        for section in remaining[course]:
            pruned = {}
            for other, options in remaining.items():  # forward checking
                if other == course:
                    continue
                pruned[other] = [o for o in options if ok(section, o)]
                if not pruned[other]:
                    break
            else:
                assigned[course] = section
                backtrack(assigned, pruned)
                del assigned[course]

    backtrack({}, domains)
    return found


def score(schedule, preferences):
    """Lower is better."""
    by_day = {}
    for section in schedule.values():
        for m in section.meetings:
            by_day.setdefault(m.day, []).append(m)
    total = 0
    for meetings in by_day.values():
        first = min(m.start for m in meetings)
        last = max(m.end for m in meetings)
        if "fewer_gaps" in preferences:
            total += (last - first) - sum(m.end - m.start for m in meetings)
        if "later_start" in preferences:
            total += 24 * 60 - first
        if "earlier_finish" in preferences:
            total += last
    return total


def best_schedule(domains, parsed, walk):
    solutions = solve(domains, parsed["rules"], walk)
    if not solutions:
        return None
    return min(solutions, key=lambda s: (score(s, parsed["preferences"]),
                                         sorted((c, x.section) for c, x in s.items())))
