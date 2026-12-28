#!/usr/bin/env python3
"""Each scenario's status from the test reports and the PR's staging verification: PASS, FAIL or NOT EXERCISED.

python3 -I <test skill>/scripts/covering-arrays/status.py .specs/<initiative>/test-scenarios.md --junit <dir> [--junit <dir>]
    [--pr-body body.md] [--scope ID,ID] [--full status.md] [--rows N]
Prints a Markdown summary short enough for a PR comment; --full writes every row. Exits 1 when a scenario failed,
was not exercised without a reason and a human's approval, any stage case failed or was not exercised without
that approval, test-scenarios.md lists a gap, --scope is given but empty, or the input cannot be read as given.
"""
import argparse
import glob
import os
import re
import string
import sys
import xml.etree.ElementTree as ET

ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+"
ROW = re.compile(r"^\| ([\w-]+-[0-9a-f]{8}) \|")
OWN = re.compile(rf"^- \*\*({ID})\*\*: (.+)$")
NOT_EXERCISED = re.compile(r"^NOT EXERCISED\b:?\s*(.*)$", re.I)
VERDICT = re.compile(r"^(PASS|FAIL)\b", re.I)
PLACEHOLDERS = {"-", "n/a", "na", "none", "tbd"}
GAPS = re.compile(r"^## Gaps \((\d+)\)")
# A verdict in capitals, or a lone verdict in any case: "Failed payment intent" in a test-data table is not one.
VERDICT_CELL = re.compile(r"(?:PASS|FAIL)(?:ED)?(?![\w-])|NOT EXERCISED\b"
                          r"|(?i:(?:pass|fail)(?:ed)?\s*(?:[:(]|$)|not exercised\s*:)")
CASE_COLUMNS = {"approved by human", "how it was verified"}


def cells(line):
    """A Markdown table row's cells; a `\\|` inside a cell is a literal pipe, as in GFM."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def clean(text):
    return re.sub(r"[`*]", "", text).strip()


def scenarios(path, problems):
    """Scenario ID -> the requirements it proves or checks; own cases keyed by their requirement ID."""
    found, head = {}, None
    for line in open(path).read().splitlines():
        if line.startswith("| ID |"):
            head = cells(line)
        m = ROW.match(line)
        if m and head:
            row = dict(zip(head, cells(line)))
            ids = row.get("Proves", "").split() + row.get("Checks", "").split()
            problems += [f"{m.group(1)}: '{i}' under Proves or Checks is not a requirement ID"
                         for i in ids if not re.fullmatch(ID, i)]
            found[m.group(1)] = ids
        m = OWN.match(line)
        if m:
            found[m.group(1)] = [m.group(1)]
        m = GAPS.match(line)
        if m and int(m.group(1)):
            problems.append(f"{path} has {m.group(1)} gaps; regenerate with 0")
    return found


def junit_results(dirs, known):
    """(ID, status, reason or evidence, approved) for every test case whose name holds a known ID."""
    pattern = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(known, key=len, reverse=True))) + r")(?![\w-])")
    out = []
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "**", "*.xml"), recursive=True)):
            for case in ET.parse(f).getroot().iter("testcase"):
                name = f"{case.get('classname', '')} {case.get('name', '')}"
                failed = case.find("failure") is not None or case.find("error") is not None
                skipped = case.find("skipped")
                for i in set(pattern.findall(name)):
                    if failed:
                        out.append((i, "FAIL", name, False))
                    elif skipped is not None:
                        why = (skipped.get("message") or "").strip() or f"test {name} skipped with no reason"
                        out.append((i, "NOT EXERCISED", why, False))
                    else:
                        out.append((i, "PASS", name, False))
    return out


def stage_results(body_path, known, problems):
    """(ID, status, reason or evidence, approved) from each table in `## Staging verification` with a Result column.
    A Scenario token that is no known ID, an unreadable Result, and a case that failed or was not exercised without
    a reason and a human's approval are problems, whatever the case names."""
    if not body_path:
        return []
    out, head, inside = [], None, False
    for n, line in enumerate(open(body_path).read().splitlines(), 1):
        if line.startswith("## "):
            inside = re.match(r"##\s+staging verification\b", line, re.I) is not None
        if not inside or not line.startswith("|"):
            head = None
            continue
        if set(line) <= set("|-: "):
            continue
        if head is None:
            head = [clean(c) for c in cells(line)]
            if "Result" not in head and (CASE_COLUMNS & {h.lower() for h in head}
                                         or any(h.lower().startswith("result") for h in head)):
                problems.append(f"body line {n}: a stage case table with no column named exactly Result")
            continue
        if "Result" not in head:
            # A case table with a misnamed verdict column would otherwise be skipped and let a FAIL through.
            if any(VERDICT_CELL.match(c) for c in map(clean, cells(line))):
                problems.append(f"body line {n}: a stage case with a verdict but no column named exactly Result")
            continue
        row = dict(zip(head, cells(line)))
        named = [i for i in clean(row.get("Scenario", "")).replace(",", " ").split() if i.lower() not in PLACEHOLDERS]
        own = [i for i in clean(row.get("Req", "")).replace(",", " ").split() if known.get(i) == [i]]
        named = named or own
        result = clean(row.get("Result", ""))
        m, verdict = NOT_EXERCISED.match(result), VERDICT.match(result)
        if m:
            status, why = "NOT EXERCISED", m.group(1).strip()
            why = why.strip(string.punctuation + " \u2013\u2014\u2026")
            why = "" if why.lower() in PLACEHOLDERS else why
        elif verdict:
            status, why = verdict.group(1).upper(), clean(row.get("How it was verified", "")) or clean(row.get("ID", ""))
        else:
            problems.append(f"body line {n}: Result '{result}' is not PASS, FAIL or NOT EXERCISED: <reason>")
            continue
        approved = clean(row.get("Approved by human", "")).lower() == "true"
        # Every stage case blocks the gate on its own, whatever it names and whatever a unit test says about that ID.
        if status == "FAIL" or (status == "NOT EXERCISED" and not (approved and why)):
            problems.append(f"body line {n}: stage case {clean(row.get('ID', ''))} is {status}"
                            + ("" if status == "FAIL" else " without a reason and a human's approval"))
        for i in named:
            if i in known:
                out.append((i, status, why, approved))
            else:
                problems.append(f"body line {n}: Scenario '{i}' is not in test-scenarios.md")
    return out


def decide(results):
    """FAIL beats PASS beats NOT EXERCISED. A not-exercised scenario is approved only by a staging row that gives a
    reason and says `Approved by human` true; that row's reason is the one shown."""
    for status in ("FAIL", "PASS"):
        hits = [e for s, e, _ in results if s == status]
        if hits:
            return status, "; ".join(hits), ""
    approving = [e for s, e, a in results if s == "NOT EXERCISED" and a and e]
    if approving:
        return "NOT EXERCISED", approving[0], "true"
    reasons = [e for s, e, _ in results if s == "NOT EXERCISED" and e]
    if reasons:
        return "NOT EXERCISED", reasons[0], "false"
    return "NOT EXERCISED", "marked NOT EXERCISED with no reason" if results else "no test and no stage case", "false"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenarios")
    ap.add_argument("--junit", action="append", default=[], help="a folder of JUnit XML reports; repeatable")
    ap.add_argument("--pr-body", help="the PR description, for its `## Staging verification` tables")
    ap.add_argument("--scope", help="every requirement ID built so far: this PR's and those merged or below it")
    ap.add_argument("--full", help="also write every scenario's row to this file")
    ap.add_argument("--rows", type=int, default=100, help="non-passing rows printed before 'and K more'")
    args = ap.parse_args()
    problems = []
    known = scenarios(args.scenarios, problems)
    problems += [] if known else [f"no scenario rows or own cases found in {args.scenarios}"]
    scope = set(args.scope.replace(",", " ").split()) if args.scope is not None else None
    if scope == set():
        problems.append("--scope is empty; leave the step out for a PR with no requirements")
    if scope is not None:
        cited = {i for ids in known.values() for i in ids}
        problems += [f"--scope {i} is cited by no scenario and no own case" for i in sorted(scope - cited)]
    # A row that proves and checks nothing (a check-only model where no check applies) asserts nothing: never in scope.
    in_scope = {k: ids for k, ids in known.items() if ids and (scope is None or set(ids) <= scope)}
    by_id = {}
    found = (junit_results(args.junit, known) if known else []) + stage_results(args.pr_body, known, problems)
    for i, status, evidence, approved in found:
        by_id.setdefault(i, []).append((status, evidence, approved))
    rows, counts, blocked = [], {"PASS": 0, "FAIL": 0, "NOT EXERCISED": 0}, 0
    for i, ids in in_scope.items():
        status, evidence, approved = decide(by_id.get(i, []))
        blocked += status == "NOT EXERCISED" and approved != "true"
        counts[status] += 1
        text = re.sub(r"\s+", " ", evidence).replace("|", "/")
        rows.append((status, approved, f"| {i} | {' '.join(ids)} | {status} | {approved} | {text} |"))
    head = ["| Scenario | Requirements | Status | Approved by human | Evidence or reason |", "|---|---|---|---|---|"]
    if args.full:
        with open(args.full, "w") as fh:
            fh.write("\n".join(head + [r for _, _, r in rows]) + "\n")
    order = {"FAIL": 0, "NOT EXERCISED": 1}
    shown = sorted((r for r in rows if r[0] != "PASS"), key=lambda r: (order[r[0]], r[1] == "true"))
    print("| Status | Scenarios |\n|---|---|")
    print("\n".join(f"| {k} | {v} |" for k, v in counts.items()))
    print(f"| NOT EXERCISED, not approved by a human | {blocked} |")
    if problems:
        print("\n**Input problems:**\n" + "\n".join(f"- {p}" for p in problems))
    print("\n" + "\n".join(head + [r for _, _, r in shown[:args.rows]]))
    if len(shown) > args.rows:
        print(f"\nand {len(shown) - args.rows} more not passing; see the full table.")
    sys.exit(1 if counts["FAIL"] or blocked or problems else 0)


if __name__ == "__main__":
    main()
