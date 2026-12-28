#!/usr/bin/env python3
"""Test scenarios from a requirements.md and the test-model.md beside it, and what the requirements leave out.

python3 -I <test skill>/scripts/covering-arrays/generate.py .specs/<initiative>/requirements.md [--strength N]
Writes test-scenarios.md beside them. Exits 1 when the report lists a gap.
"""
import sys
import os

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import argparse  # noqa: E402
import hashlib  # noqa: E402

from covering import cond_holds, generate, valid_rows  # noqa: E402
from spec_model import load  # noqa: E402

ALL_AT_MOST = 2000
SECTIONS = [
    ("unmodelled", "Requirements with no condition and no own case"),
    ("unreached", "Conditions no valid combination reaches"),
    ("unused", "Input values no requirement tells apart"),
    ("no-answer", "Combinations where no requirement states the answer"),
    ("conflict", "Combinations where answers with different Expects apply"),
]


def untold(model, conds):
    """Input values no clause names, once a parameter's one remaining valid value is taken as its baseline, and
    error values no outcome names as its own."""
    named = {(cl[0], v) for c in conds for cl in c["cond"] for v in cl[2]}
    answered = {(cl[0], v) for c in conds if c["kind"] == "outcome" for cl in c["cond"] if cl[1] != "!=" for v in cl[2]}
    found = []
    for param in sorted(model.inputs):
        errors = [v for v in model.domain[param] if (param, v) in model.negatives]
        left = [v for v in model.domain[param] if (param, v) not in named and v not in errors]
        if len(left) > 1:
            found += [f"{model.name}: {param} = {v}" for v in left]
        found += [f"{model.name}: {param} = ~{v}, an error value no outcome answers" for v in errors
                  if (param, v) not in answered]
    return found


def judge(model, conds, keys, row, gaps):
    """The conditions a row meets; records a missing or conflicting answer for it."""
    hits = [i for i, c in enumerate(conds) if cond_holds(c["cond"], row) is True]
    outcomes = [conds[i] for i in hits if conds[i]["kind"] == "outcome"]
    where = ", ".join(f"{f} = {row[f]}" for f in model.names if f in keys or (f, row[f]) in model.negatives)
    if keys and not outcomes:
        gaps["no-answer"].add(f"{model.name}: {where}")
    if len({c["expect"] for c in outcomes}) > 1:
        gaps["conflict"].add(f"{model.name}: {where} ({' and '.join(sorted({c['id'] for c in outcomes}))})")
    return hits, outcomes


def row_id(model, row):
    """A name that stays with the row's values when other rows come and go."""
    values = "|".join(f"{f}={row[f]}" for f in model.names)
    return f"{model.name}-{hashlib.sha1(values.encode()).hexdigest()[:8]}"


def committed(path, models):
    """Each model's scenarios in an earlier test-scenarios.md, so a regenerated t-way set keeps them first."""
    if not os.path.exists(path):
        return {}
    found, current, head = {}, None, None
    for line in open(path).read().splitlines():
        if line.startswith("## "):
            current, head = line[3:].split(":")[0].strip(), None
            if line.split(":", 1)[-1].strip().startswith("all,"):
                current = None
        elif current in models and line.startswith("| ID |"):
            head = [c.strip() for c in line.strip().strip("|").split("|")][1:]
        elif head and line.startswith(f"| {current}-"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")][1:]
            names = models[current].names
            if head[:len(names)] == names:
                found.setdefault(current, []).append(dict(zip(names, cells)))
    return found


def pick_rows(model, conds, keys, cap, gaps, prior=()):
    """Every valid row is judged once; the scenarios are all of them or a t-way set plus a row per condition."""
    count, kept, witness = 0, [], {}
    for row in valid_rows(model):
        count += 1
        if count <= ALL_AT_MOST:
            kept.append(row)
        for i in judge(model, conds, keys, row, gaps)[0]:
            witness.setdefault(i, row)
    gaps["unreached"] += [f"{model.name}: {c['id']} when {c['text']}"
                          for i, c in enumerate(conds) if i not in witness]
    if count <= ALL_AT_MOST:
        return "all", kept, count
    t = min(model.strength, cap, len(model.names))
    label = f"{t}-way" + (f", capped by --strength {cap}" if t < min(model.strength, len(model.names)) else "")
    rows = generate(model, t, prior=prior)
    reached = {i for row in rows for i, c in enumerate(conds) if cond_holds(c["cond"], row) is True}
    for i in sorted(witness):
        if i not in reached:
            rows.append(witness[i])
            reached |= {j for j, c in enumerate(conds) if cond_holds(c["cond"], witness[i]) is True}
    return label, rows, count


def run_model(model, conds, cap, gaps, prior=()):
    keys = {cl[0] for c in conds if c["kind"] == "outcome" for cl in c["cond"]}
    label, rows, count = pick_rows(model, conds, keys, cap, gaps, prior)
    head = ["ID"] + model.names + ["Expect", "Proves", "Checks"]
    table = [f"## {model.name}: {label}, {len(rows)} scenarios of {count} valid combinations", "",
             "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    ids = [row_id(model, row) for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{model.name}: two scenarios share an ID")
    for rid, row in zip(ids, rows):
        hits, outcomes = judge(model, conds, keys, row, {"no-answer": set(), "conflict": set()})
        checks = sorted({conds[i]["id"] for i in hits if conds[i]["kind"] == "check"})
        expect = "; ".join(dict.fromkeys(c["expect"] for c in outcomes)) or ("none stated" if keys else "")
        cells = [rid] + [row[f] for f in model.names] + [expect, " ".join(c["id"] for c in outcomes), " ".join(checks)]
        table.append("| " + " | ".join(cells) + " |")
    return f"| {model.name} | {label} | {len(rows)} | {count} |", table + [""]


def strength(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("--strength is 1 or more")
    return value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("requirements")
    ap.add_argument("--strength", type=strength,
                    help="cap every model's strength for a quick local run; writes test-scenarios.capped.md")
    args = ap.parse_args()
    name = "test-scenarios.capped.md" if args.strength else "test-scenarios.md"
    title, requirements, models, conditions, own = load(args.requirements)
    folder = os.path.dirname(os.path.abspath(args.requirements))
    prior = committed(os.path.join(folder, "test-scenarios.md"), models)
    covered = {c["id"] for c in conditions} | {rid for rid, _ in own}
    gaps = {"unmodelled": [r for r in requirements if r not in covered], "unreached": [], "unused": [],
            "no-answer": set(), "conflict": set()}
    summary, tables, unjudged = [], [], []
    for model_name, model in models.items():
        conds = [c for c in conditions if c["model"] == model_name]
        gaps["unused"] += untold(model, conds)
        if not any(c["kind"] == "outcome" for c in conds):
            unjudged.append(model_name)
        line, table = run_model(model, conds, args.strength or 6, gaps, prior.get(model_name, ()))
        summary.append(line)
        tables += table
    path = os.path.join(folder, name)
    write_report(path, title, gaps, summary, tables, own, unjudged)
    total = sum(len(v) for v in gaps.values())
    print(f"{total} gaps; see {path}")
    sys.exit(1 if total else 0)


def write_report(path, title, gaps, summary, tables, own, unjudged):
    total = sum(len(v) for v in gaps.values())
    lines = [f"# Test scenarios: {title.removeprefix('Test model: ')}", "",
             "Generated by the covering-arrays `generate.py` from `requirements.md` and `test-model.md`. "
             "Do not edit by hand. One test per scenario, named by its ID.", "",
             "| Model | Strength | Scenarios | Valid combinations |", "|---|---|---|---|", *summary, "",
             f"## Gaps ({total})", ""]
    for key, heading in SECTIONS:
        items = sorted(gaps[key])
        lines += [f"### {heading} ({len(items)})", ""] + ([f"- {x}" for x in items] or ["None."]) + [""]
    lines += ["## Own cases", ""] + [f"- **{rid}**: {what}" for rid, what in own]
    lines += ["", "## Models with no answer to check", "",
              "These models state checks only, so a scenario in them is never reported for a missing answer: "
              + (", ".join(unjudged) or "none") + ".", "", *tables]
    with open(path, "w") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    main()
