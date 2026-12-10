"""Language-model parser: free text -> validated rules."""
import json

from .rules import validate

PROMPT = """Turn a student's class-schedule request into JSON. Reply with JSON only.

Format: {"rules": [...], "preferences": [...]}
Hard rules (times are 24-hour "HH:MM"; days are letters from MTWRF, R = Thursday;
omit "days" when the rule applies every day):
  {"type": "earliest_start", "time": T, "days": D}   no class starts before T
  {"type": "latest_end", "time": T, "days": D}       every class ends by T
  {"type": "day_off", "days": D}
  {"type": "blocked_time", "start": T, "end": T, "days": D}
  {"type": "max_walk", "minutes": N}
Soft preferences (wishes, not requirements): "fewer_gaps", "later_start", "earlier_finish".
If the request is already covered by a hard rule, such as "done early", "leave early", or "no 8 AMs", output only that rule and leave "preferences" empty. Never add earlier_finish or later_start for those phrases.

Fixed meanings: "no 8 AMs" or "nothing early" = earliest_start 09:00.
"keep lunch free" = blocked_time 12:00 to 13:00. Do not invent rules the student did not ask for.

"leave early" or "done early" = latest_end 14:00. If the student names a time, use that time.
Add a soft preference only for wishes not already covered by a hard rule.

Examples:
Request: No 8 AMs please, and I'd love not to have big gaps.
{"rules": [{"type": "earliest_start", "time": "09:00"}], "preferences": ["fewer_gaps"]}
Request: I work Tuesday and Thursday afternoons from 2 to 5.
{"rules": [{"type": "blocked_time", "start": "14:00", "end": "17:00", "days": "TR"}], "preferences": []}
Request: Fridays off. I can't walk more than 8 minutes between classes.
{"rules": [{"type": "day_off", "days": "F"}, {"type": "max_walk", "minutes": 8}], "preferences": []}

Request: """


def extract_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON in reply")
    return json.loads(text[start:end + 1])


def parse_request(request, llm, tries=2):
    """Return validated rules, or None if every attempt fails the schema check."""
    for attempt in range(tries):
        try:
            return validate(extract_json(llm(PROMPT + request, attempt)))
        except ValueError:   # includes json.JSONDecodeError
            continue
    return None
