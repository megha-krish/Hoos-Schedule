"""Course titles, groups, and lab/discussion pairing.

A lab or discussion is stored as its own course named "<course> Lab" or
"<course> Discussion". It always goes with its lecture.
"""
import csv
import os

SUFFIXES = (" Lab", " Discussion")


def is_companion(name):
    return name.endswith(SUFFIXES)


def base_of(name):
    for s in SUFFIXES:
        if name.endswith(s):
            return name[:-len(s)]
    return name


def companions(base, sections):
    return [c for c in sorted(sections) if is_companion(c) and base_of(c) == base]


def load_catalog(path):
    """courses.csv columns: course,title,group. Missing file means no titles."""
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        return {r["course"].strip(): {"title": (r.get("title") or "").strip(),
                                      "group": (r.get("group") or "").strip()}
                for r in csv.DictReader(f)}


def pairing_problems(selected, sections):
    """Messages for any lecture picked without its lab/discussion, or the reverse."""
    chosen, problems = set(selected), []
    for course in selected:
        if is_companion(course):
            if base_of(course) not in chosen:
                problems.append(f"{course} goes with {base_of(course)}. Add {base_of(course)} too.")
            continue
        for extra in companions(course, sections):
            if extra not in chosen:
                kind = extra[len(course) + 1:].lower()
                problems.append(f"{course} needs its {kind} section. Add {extra}.")
    return problems
