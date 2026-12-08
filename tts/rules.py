"""The rule schema shared by the parser, solver and checker."""
from .data import DAYS, to_min

# Two classes count as "back to back" (for max_walk) if the gap is at most this many minutes.
BACK_TO_BACK_GAP = 30

HARD = {
    "earliest_start": {"time"},   # no class starts before `time`
    "latest_end": {"time"},       # every class ends by `time`
    "day_off": set(),             # no class on `days`
    "blocked_time": {"start", "end"},  # keep this window free
    "max_walk": {"minutes"},      # walk between back-to-back classes
}
SOFT = {"fewer_gaps", "later_start", "earlier_finish"}


def _norm_days(days):
    if not isinstance(days, str) or not days or any(d not in DAYS for d in days.upper()):
        raise ValueError(f"days must be letters from {DAYS}, got {days!r}")
    return "".join(d for d in DAYS if d in days.upper())


def validate_rule(rule):
    if not isinstance(rule, dict) or rule.get("type") not in HARD:
        raise ValueError(f"unknown rule: {rule!r}")
    kind = rule["type"]
    required = HARD[kind] | ({"days"} if kind == "day_off" else set())
    allowed = required | {"type"} | (set() if kind == "max_walk" else {"days"})
    if not required <= set(rule) or not set(rule) <= allowed:
        raise ValueError(f"wrong fields for {kind}: {rule!r}")
    out = {"type": kind}
    for key in ("time", "start", "end"):
        if key in rule:
            if not isinstance(rule[key], str):
                raise ValueError(f"{key} must be 'HH:MM'")
            m = to_min(rule[key])
            out[key] = f"{m // 60:02d}:{m % 60:02d}"
    if kind == "blocked_time" and to_min(out["end"]) <= to_min(out["start"]):
        raise ValueError("blocked_time ends before it starts")
    if kind == "max_walk":
        n = rule["minutes"]
        if isinstance(n, bool) or not isinstance(n, (int, float)) or n < 0:
            raise ValueError("minutes must be a non-negative number")
        out["minutes"] = int(n) if n == int(n) else n
    else:
        out["days"] = _norm_days(rule.get("days", DAYS))
    return out


def validate(parsed):
    """Return {'rules': [...], 'preferences': [...]} or raise ValueError."""
    if not isinstance(parsed, dict) or not set(parsed) <= {"rules", "preferences"}:
        raise ValueError("expected an object with 'rules' and 'preferences'")
    rules = parsed.get("rules", [])
    prefs = parsed.get("preferences", [])
    if not isinstance(rules, list) or not isinstance(prefs, list):
        raise ValueError("'rules' and 'preferences' must be lists")
    if any(not isinstance(p, str) or p not in SOFT for p in prefs):
        raise ValueError(f"unknown preference in {prefs}")
    return {"rules": [validate_rule(r) for r in rules], "preferences": sorted(set(prefs))}


def describe(rule):
    days = rule.get("days", "")
    on = "" if days in ("", DAYS) else f" on {days}"
    kind = rule["type"]
    if kind == "earliest_start":
        return f"no class before {rule['time']}{on}"
    if kind == "latest_end":
        return f"done by {rule['time']}{on}"
    if kind == "day_off":
        return f"no classes on {days}"
    if kind == "blocked_time":
        return f"free from {rule['start']} to {rule['end']}{on}"
    return f"at most {rule['minutes']} minutes of walking between back-to-back classes"
