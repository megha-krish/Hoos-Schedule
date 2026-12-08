"""python -m tts.evaluate --data data/real --split test"""
import argparse
import json
import os
from collections import Counter

from .baselines import greedy, llm_only
from .checker import brute_force_feasible, violations
from .data import WalkTimes, load_sections, pick_domains
from .keyword_parser import keyword_parse
from .llm import make_llm
from .parser import parse_request
from .rules import validate
from .solver import best_schedule


def rule_keys(parsed):
    keys = Counter(json.dumps(r, sort_keys=True) for r in parsed["rules"])
    keys.update(parsed["preferences"])
    return keys


def parse_scores(pairs):
    exact = tp = n_pred = n_gold = 0
    for gold, pred in pairs:
        g = rule_keys(gold)
        p = rule_keys(pred) if pred else Counter()
        exact += pred is not None and g == p
        tp += sum((g & p).values())
        n_pred += sum(p.values())
        n_gold += sum(g.values())
    return {"exact": exact, "n": len(pairs),
            "precision": tp / n_pred if n_pred else 0.0,
            "recall": tp / n_gold if n_gold else 0.0}


def outcome(status, schedule, gold, feasible, walk):
    """Judge a system's answer against the HAND-LABELED rules, not the parsed ones."""
    if status == "error":
        return "error"
    if status == "infeasible":
        return "false_infeasible" if feasible else "correct_infeasible"
    return "violation" if violations(schedule, gold["rules"], walk) else "valid"


def run(requests, sections, walk, llm):
    results, parses = [], {"llm": [], "keyword": []}
    for item in requests:
        domains = pick_domains(sections, item["courses"])
        gold = validate(item["gold"])
        feasible = brute_force_feasible(domains, gold["rules"], walk)
        parsed = {"llm": parse_request(item["request"], llm), "keyword": keyword_parse(item["request"])}
        for name in parses:
            parses[name].append((gold, parsed[name]))
        row = {"id": item["id"], "request": item["request"], "feasible": feasible,
               "gold": gold, "parsed": parsed, "outcomes": {}}
        for system, which, builder in (("ours", "llm", best_schedule),
                                       ("keyword+solver", "keyword", best_schedule),
                                       ("llm_parser+greedy", "llm", greedy)):
            if parsed[which] is None:
                status, schedule = "error", None
            else:
                schedule = builder(domains, parsed[which], walk)
                status = "schedule" if schedule else "infeasible"
            row["outcomes"][system] = outcome(status, schedule, gold, feasible, walk)
        status, schedule = llm_only(item["request"], domains, walk, llm)
        row["outcomes"]["llm_only"] = outcome(status, schedule, gold, feasible, walk)
        results.append(row)
    return results, {k: parse_scores(v) for k, v in parses.items()}


def report(results, parses):
    n = len(results)
    lines = [f"Requests: {n} ({sum(r['feasible'] for r in results)} feasible)", "",
             "Parser          all-rules-correct   precision   recall"]
    for name, s in parses.items():
        lines.append(f"{name:<16}{s['exact']:>8}/{s['n']:<10}{s['precision']:>8.1%}{s['recall']:>10.1%}")
    cols = ["valid", "correct_infeasible", "violation", "false_infeasible", "error"]
    lines += ["", f"{'System':<20}" + "".join(f"{c:>20}" for c in cols)]
    for system in results[0]["outcomes"]:
        counts = Counter(r["outcomes"][system] for r in results)
        lines.append(f"{system:<20}" + "".join(f"{f'{counts[c]} ({counts[c] / n:.0%})':>20}" for c in cols))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/real")
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--out", default="results")
    args = ap.parse_args()
    sections = load_sections(os.path.join(args.data, "sections.csv"))
    walk = WalkTimes.load(os.path.join(args.data, "walk_times.csv"))
    with open(os.path.join(args.data, "requests.jsonl")) as f:
        requests = [json.loads(line) for line in f if line.strip()]
    requests = [r for r in requests if r["split"] == args.split]
    if not requests:
        raise SystemExit(f"no requests with split={args.split}")
    llm = make_llm()
    results, parses = run(requests, sections, walk, llm)
    text = f"Model: {llm.name}  Data: {args.data}  Split: {args.split}\n" + report(results, parses)
    print(text)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, f"{args.split}.json"), "w") as f:
        json.dump(results, f, indent=1)
    with open(os.path.join(args.out, f"{args.split}.txt"), "w") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main()
