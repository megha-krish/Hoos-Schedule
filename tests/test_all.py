import random
from itertools import product

from tts.baselines import greedy, llm_only
from tts.checker import brute_force_feasible, violations
from tts.conflicts import explain, minimal_conflict
from tts.data import Meeting, Section, WalkTimes, load_sections, pick_domains
from tts.evaluate import run
from tts.keyword_parser import keyword_parse
from tts.parser import parse_request
from tts.rules import validate
from tts.solver import solve


def random_problem(rng):
    buildings = "ABC"
    walk = WalkTimes({(a, b): rng.choice([3, 8, 14, 20]) for a in buildings for b in buildings if a < b})
    domains = {}
    for c in range(rng.randint(2, 5)):
        options = []
        for s in range(rng.randint(1, 5)):
            start = rng.randrange(8 * 60, 17 * 60, 15)
            end = start + rng.choice([50, 75])
            where = rng.choice(buildings)
            options.append(Section(f"C{c}", str(s), tuple(
                Meeting(d, start, end, where) for d in rng.choice(["MWF", "TR", "MW", "F"]))))
        domains[f"C{c}"] = options
    pool = [{"type": "earliest_start", "time": "09:00"}, {"type": "latest_end", "time": "15:00", "days": "F"},
            {"type": "day_off", "days": "F"}, {"type": "max_walk", "minutes": 8},
            {"type": "blocked_time", "start": "12:00", "end": "13:00"}]
    rules = validate({"rules": rng.sample(pool, rng.randint(0, 4))})["rules"]
    return domains, rules, walk


def test_solver_matches_brute_force():
    rng = random.Random(0)
    for _ in range(1500):
        domains, rules, walk = random_problem(rng)
        expected = {tuple(s.section for s in combo) for combo in product(*domains.values())
                    if not violations(dict(zip(domains, combo)), rules, walk)}
        got = {tuple(sol[c].section for c in domains) for sol in solve(domains, rules, walk)}
        assert got == expected


def test_conflicts_are_minimal():
    rng = random.Random(1)
    seen = 0
    for _ in range(1500):
        domains, rules, walk = random_problem(rng)
        core = minimal_conflict(domains, rules, walk)
        if core:
            seen += 1
            assert not brute_force_feasible(domains, core, walk)
            for i in range(len(core)):
                assert brute_force_feasible(domains, core[:i] + core[i + 1:], walk)
    assert seen > 50


def toy():
    sections = load_sections("data/toy/sections.csv")
    return sections, WalkTimes.load("data/toy/walk_times.csv")


def test_parser_rejects_bad_output():
    assert parse_request("x", lambda p, a=0: "sure!") is None
    assert parse_request("x", lambda p, a=0: '{"rules": [{"type": "nope"}]}') is None
    assert parse_request("x", lambda p, a=0: '```json\n{"rules": []}\n```') == {"rules": [], "preferences": []}


def test_keyword_parser():
    got = keyword_parse("No 8 AMs, done by 2 PM on Fridays, and at most 10 minutes of walking.")
    assert got["rules"] == validate({"rules": [
        {"type": "earliest_start", "time": "09:00"},
        {"type": "latest_end", "time": "14:00", "days": "F"},
        {"type": "max_walk", "minutes": 10}]})["rules"]


def test_pipeline_with_fake_model():
    sections, walk = toy()
    domains = pick_domains(sections, ["DEMO 101", "DEMO 202", "DEMO 303"])
    assert explain(domains, validate({"rules": [{"type": "latest_end", "time": "09:00"}]})["rules"], walk)["core"]
    assert greedy(domains, {"rules": [], "preferences": []}, walk) is not None
    fake = lambda p, a=0: '{"schedule": null}' if "Pick exactly" in p else '{"rules": []}'
    assert llm_only("x", domains, walk, fake) == ("infeasible", None)
    requests = [{"id": "t", "split": "dev", "courses": list(domains), "request": "x", "gold": {"rules": []}}]
    results, scores = run(requests, sections, walk, fake)
    assert results[0]["outcomes"]["ours"] == "valid"
    assert results[0]["outcomes"]["llm_only"] == "false_infeasible"
    assert scores["llm"]["exact"] == 1
