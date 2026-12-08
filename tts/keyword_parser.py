"""Baseline parser: regular expressions only.

Freeze this before looking at the test requests, or the comparison is not fair.
"""
import re

from .rules import validate

DAY_WORDS = {"monday": "M", "tuesday": "T", "wednesday": "W", "thursday": "R", "friday": "F"}


def _hhmm(hour, minute, half):
    hour, minute = int(hour), int(minute or 0)
    half = (half or "").lower().replace(".", "")
    if half == "pm" and hour < 12:
        hour += 12
    elif half == "am" and hour == 12:
        hour = 0
    elif not half and 1 <= hour <= 7:
        hour += 12
    return f"{hour:02d}:{minute:02d}"


def keyword_parse(request):
    rules, prefs = [], []
    time = r"(\d{1,2})(?::(\d{2}))?\s*([ap]\.?m\.?)?"
    for clause in re.split(r"[.;,]| and | but ", request.lower()):
        days = "".join(v for k, v in DAY_WORDS.items() if k in clause)
        extra = {"days": days} if days else {}
        if re.search(r"no 8 ?ams?|nothing early", clause):
            rules.append({"type": "earliest_start", "time": "09:00", **extra})
        elif m := re.search(r"(?:nothing|no class(?:es)?) before " + time, clause):
            rules.append({"type": "earliest_start", "time": _hhmm(*m.groups()), **extra})
        elif m := re.search(r"(?:done|finished|out) by " + time, clause):
            rules.append({"type": "latest_end", "time": _hhmm(*m.groups()), **extra})
        elif days and re.search(r"\boff\b|no class", clause):
            rules.append({"type": "day_off", "days": days})
        if "lunch" in clause:
            rules.append({"type": "blocked_time", "start": "12:00", "end": "13:00", **extra})
        if "walk" in clause and (m := re.search(r"(\d+)\s*min", clause)):
            rules.append({"type": "max_walk", "minutes": int(m.group(1))})
        if "gap" in clause:
            prefs.append("fewer_gaps")
    good = []
    for rule in rules:
        try:
            good.extend(validate({"rules": [rule]})["rules"])
        except ValueError:
            pass
    return {"rules": good, "preferences": sorted(set(prefs))}
