"""Independent answer key. Deliberately does NOT import the solver, so a solver bug
cannot hide itself during evaluation."""
from itertools import combinations, product

from .data import to_min
from .rules import BACK_TO_BACK_GAP, describe


def violations(schedule, rules, walk):
    found = []
    meetings = [(c, m) for c, s in schedule.items() for m in s.meetings]
    for r in rules:
        if r["type"] == "max_walk":
            continue
        for course, m in meetings:
            if m.day not in r["days"]:
                continue
            bad = (r["type"] == "day_off"
                   or (r["type"] == "earliest_start" and m.start < to_min(r["time"]))
                   or (r["type"] == "latest_end" and m.end > to_min(r["time"]))
                   or (r["type"] == "blocked_time"
                       and max(m.start, to_min(r["start"])) < min(m.end, to_min(r["end"]))))
            if bad:
                found.append(f"{course} breaks: {describe(r)}")
    for (c1, a), (c2, b) in combinations(meetings, 2):
        if c1 == c2 or a.day != b.day:
            continue
        if max(a.start, b.start) < min(a.end, b.end):
            found.append(f"{c1} overlaps {c2} on {a.day}")
            continue
        first, second = sorted((a, b), key=lambda m: m.start)
        gap = second.start - first.end
        minutes = walk.get(first.building, second.building)
        if minutes > gap:
            found.append(f"cannot walk from {c1} to {c2} in time on {a.day}")
        for r in rules:
            if r["type"] == "max_walk" and gap <= BACK_TO_BACK_GAP and minutes > r["minutes"]:
                found.append(f"{c1}/{c2} breaks: {describe(r)}")
    return found


def brute_force_feasible(domains, rules, walk, cap=2_000_000):
    size = 1
    for options in domains.values():
        size *= len(options)
    if size > cap:
        raise ValueError(f"{size} combinations is too many for brute force")
    return any(not violations(dict(zip(domains, combo)), rules, walk)
               for combo in product(*domains.values()))
