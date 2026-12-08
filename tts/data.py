"""Load sections and walking times. Times are stored as minutes after midnight."""
import csv
from dataclasses import dataclass

DAYS = "MTWRF"


def to_min(hhmm):
    h, m = hhmm.strip().split(":")
    h, m = int(h), int(m)
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"bad time {hhmm!r}")
    return h * 60 + m


def fmt(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@dataclass(frozen=True)
class Meeting:
    day: str
    start: int
    end: int
    building: str


@dataclass(frozen=True)
class Section:
    course: str
    section: str
    meetings: tuple
    prof: str = ""

    def __str__(self):
        parts = [f"{m.day} {fmt(m.start)}-{fmt(m.end)} {m.building}" for m in self.meetings]
        return f"{self.course} {self.section}: " + "; ".join(parts)


def load_sections(path):
    """CSV columns: course,section,days,start,end,building (repeat rows for extra meetings)."""
    grouped, profs = {}, {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["course"].strip(), row["section"].strip())
            start, end = to_min(row["start"]), to_min(row["end"])
            days = row["days"].strip().upper()
            if end <= start or not days or any(d not in DAYS for d in days):
                raise ValueError(f"bad row: {row}")
            profs[key] = (row.get("prof") or "").strip() or profs.get(key, "")
            grouped.setdefault(key, []).extend(
                Meeting(d, start, end, row["building"].strip()) for d in days)
    courses = {}
    for (course, sec), meetings in grouped.items():
        courses.setdefault(course, []).append(Section(course, sec, tuple(meetings), profs[(course, sec)]))
    return courses


class WalkTimes:
    def __init__(self, table=None):
        self.table = dict(table or {})

    @classmethod
    def load(cls, path):
        """CSV columns: from,to,minutes (one direction is enough)."""
        with open(path, newline="") as f:
            return cls({(r["from"], r["to"]): float(r["minutes"]) for r in csv.DictReader(f)})

    def get(self, a, b):
        if a == b:
            return 0.0
        for key in ((a, b), (b, a)):
            if key in self.table:
                return self.table[key]
        raise KeyError(f"no walking time between {a!r} and {b!r}")


def pick_domains(sections, wanted):
    missing = [c for c in wanted if c not in sections]
    if missing:
        raise KeyError(f"courses not in data: {missing}")
    return {c: list(sections[c]) for c in wanted}
