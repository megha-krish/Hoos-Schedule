"""Schedule-building baselines."""
from .parser import extract_json
from .solver import allowed_alone, compatible


def greedy(domains, parsed, walk):
    """Take courses in the listed order, first section that fits, never backtrack."""
    chosen = {}
    for course, options in domains.items():
        for s in options:
            if allowed_alone(s, parsed["rules"]) and all(
                    compatible(s, t, parsed["rules"], walk) for t in chosen.values()):
                chosen[course] = s
                break
        else:
            return None
    return chosen


def llm_only(request, domains, walk, llm):
    """The model sees the data and the request and picks sections itself.

    Returns (status, schedule) where status is 'schedule', 'infeasible' or 'error'.
    """
    listing = "\n".join(str(s) for options in domains.values() for s in options)
    buildings = sorted({m.building for o in domains.values() for s in o for m in s.meetings})
    walks = "\n".join(f"{a} to {b}: {walk.get(a, b):g} min"
                      for i, a in enumerate(buildings) for b in buildings[i + 1:])
    prompt = (
        "Pick exactly one section per course so that no classes overlap, there is time to walk "
        "between buildings, and the student's request is satisfied. A walking limit applies to "
        "classes 30 minutes apart or less. 'No 8 AMs' means nothing before 09:00; "
        "'lunch' means 12:00 to 13:00.\n\n"
        f"Courses: {', '.join(domains)}\n\nSections:\n{listing}\n\nWalking times:\n{walks}\n\n"
        f"Request: {request}\n\nReply with JSON only: "
        '{"schedule": {"<course>": "<section>"}} or {"schedule": null} if impossible.')
    try:
        picked = extract_json(llm(prompt))["schedule"]
        if picked is None:
            return "infeasible", None
        if set(picked) != set(domains):
            return "error", None
        def find(course):
            label = str(picked[course]).strip()
            return next(s for s in domains[course]
                        if label in (s.section, f"{course} {s.section}"))
        return "schedule", {c: find(c) for c in domains}
   
    except (ValueError, KeyError, TypeError, StopIteration):
        return "error", None
