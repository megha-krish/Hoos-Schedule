"""Deletion filter: shrink an unsatisfiable rule set to a minimal conflicting subset."""
from .rules import describe
from .solver import solve


def minimal_conflict(domains, rules, walk):
    """None if satisfiable. [] if the courses clash with no student rules at all."""
    if solve(domains, rules, walk, limit=1):
        return None
    if not solve(domains, [], walk, limit=1):
        return []
    core = list(rules)
    i = 0
    while i < len(core):
        trial = core[:i] + core[i + 1:]
        if solve(domains, trial, walk, limit=1):
            i += 1          # needed for the conflict, keep it
        else:
            core = trial    # not needed, drop it
    return core


def explain(domains, rules, walk, llm=None):
    core = minimal_conflict(domains, rules, walk)
    if core is None:
        return None
    if not core:
        text = "These courses cannot be taken together, even with no preferences."
    else:
        text = "These preferences cannot all be met together: " + "; ".join(map(describe, core)) + "."
        fixes = []
        for rule in core:
            rest = list(rules)
            rest.remove(rule)
            if solve(domains, rest, walk, limit=1):
                fixes.append(describe(rule))
        if len(core) == 1 and fixes:
            text = (f"No schedule fits this preference: {describe(core[0])}. "
                    "Try changing or removing it, and we can build a schedule.")
        elif fixes:
            text += " Removing any one of these would let us build a schedule: " + "; ".join(fixes) + "."
        else:
            text += " There is more than one clash, so removing just one preference is not enough."
        if llm:
            text = llm("Rewrite this for a student in two friendly sentences. Do not add or remove "
                   "any rule, time or fact.\n\n" + text).strip()
        return {"core": core, "text": text}
