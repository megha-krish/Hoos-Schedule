"""Warn about missing prerequisites. This does not change which schedules are built.

prereqs.csv columns: course,requires
  ';' separates things that are all needed, '|' separates alternatives.
"""
import csv
import os


def load_prereqs(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        return {row["course"].strip(): [[c.strip() for c in group.split("|")]
                                        for group in (row["requires"] or "").split(";") if group.strip()]
                for row in csv.DictReader(f)}


def check(selected, completed, prereqs):
    """Return (warnings, unchecked course names). Labs follow their lecture, so skip them."""
    warnings, unchecked, done = [], [], set(completed)
    for course in selected:
        if course.endswith(" Lab"):
            continue
        if course not in prereqs:
            unchecked.append(course)
            continue
        missing = [" or ".join(group) for group in prereqs[course] if not done & set(group)]
        if missing:
            warnings.append(f"{course} needs " + ", and ".join(missing) + ".")
    return warnings, unchecked


def options(sections, prereqs):
    """Courses a student can tick as already completed."""
    if not prereqs:
        return []
    named = {c for groups in prereqs.values() for group in groups for c in group}
    return sorted(named | {c for c in sections if not c.endswith(" Lab")})