#!/usr/bin/env python3
"""Grade a round of the customer-docs evals: code checks, blind copies for the judge, and the merged grades.

The workspace is the one skill-creator lays out: <workspace>/<case>/<config>/outputs/article.md (and reply.md),
with <config> one of with_skill, without_skill, old_skill. Each case's code checks live in
evals/<case>/code-checks.json: "forbidden" terms, UI labels that must be "bold", messages that must be "quotes",
and "graded_by_code": the grader files those checks stand for, so the judge does not grade them twice.

  code  <workspace>             run check_article.py and the code checks; writes <run>/code_grades.json
  blind <workspace> <judge-dir> copy each article, its inputs and its judged checks to an anonymous folder
                                (article-NNN) with checks.json and judge-prompt.md; writes <judge-dir>/mapping.json
  merge <workspace> <judge-dir> read each <judge-dir>/article-NNN/judged.json and write <run>/grading.json

A judge (a person, or one model call per anonymous folder) reads judge-prompt.md in its folder and writes
judged.json. See references/judging-articles.md for the rules the prompt follows.

Usage: python3 -I grade_evals.py code|blind|merge <workspace> [<judge-dir>]
"""
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
EVALS = SKILL / "evals"
CHECK = SKILL / "scripts" / "check_article.py"
PROMPT = SKILL / "scripts" / "judge-prompt.md"
CONFIGS = ("with_skill", "without_skill", "old_skill")
CODE_GRADERS = ("01-", "02-")  # graded by code in every case
TODO_ALLOWED = "check_article.py reports 0 findings on article.md (a visible TODO for an article not yet written is allowed)"


def flat(text):
    return re.sub(r"\s+", " ", re.sub(r"\*\*|`", "", text)).strip()


def runs(workspace):
    for case in sorted(p for p in workspace.iterdir() if p.is_dir() and (EVALS / p.name).is_dir()):
        for config in CONFIGS:
            if (case / config / "outputs").is_dir():
                yield case.name, config, case / config


def code(workspace):
    for case, config, run in runs(workspace):
        article = run / "outputs" / "article.md"
        raw = article.read_text() if article.exists() else ""
        text = re.sub(r"\s+", " ", raw)
        checks = json.loads((EVALS / case / "code-checks.json").read_text())
        grades = []
        out = subprocess.run([sys.executable, "-I", str(CHECK), str(article)], capture_output=True, text=True)
        findings = [line.split(": ", 1)[1] for line in out.stdout.splitlines()[:-1]]
        real = [f for f in findings if not f.startswith("todo:")]
        grades.append({"text": TODO_ALLOWED, "passed": not real,
                       "evidence": f"{len(real)} findings, {len(findings) - len(real)} TODO; " + " | ".join(real[:6])})
        hits = [t for t in checks.get("forbidden", []) if re.search(rf"(?<![\w/]){re.escape(t)}(?!\w)", text)]
        grades.append({"text": "article.md contains none of: " + ", ".join(checks.get("forbidden", [])),
                       "passed": not hits, "evidence": "found: " + ", ".join(hits) if hits else "none found"})
        if checks.get("bold"):
            missing = [label for label in checks["bold"] if f"**{label}**" not in text]
            grades.append({"text": "article.md shows " + ", ".join(f"**{l}**" for l in checks["bold"]) + " in bold, spelled exactly",
                           "passed": not missing, "evidence": "missing: " + ", ".join(missing) if missing else "all present"})
        if checks.get("quotes"):
            missing = [q for q in checks["quotes"] if q.rstrip(".") not in text]
            grades.append({"text": "article.md quotes exactly: " + " / ".join(checks["quotes"]), "passed": not missing,
                           "evidence": "missing: " + " / ".join(missing) if missing else "all quoted"})
        (run / "code_grades.json").write_text(json.dumps(grades, indent=2) + "\n")
        print(case, config, ["PASS" if g["passed"] else "FAIL" for g in grades])


def judged_checks(case):
    by_code = set(json.loads((EVALS / case / "code-checks.json").read_text()).get("graded_by_code", []))
    checks = []
    for grader in sorted((EVALS / case / "graders").glob("*.md")):
        if grader.name.startswith(CODE_GRADERS) or grader.stem in by_code:
            continue
        checks.append({"id": grader.stem, "check": grader.read_text().split("---")[-1].strip()})
    return checks


def blind(workspace, judge_dir):
    if judge_dir.exists():
        shutil.rmtree(judge_dir)
    all_runs = list(runs(workspace))
    names = random.sample(range(100, 1000), len(all_runs))
    random.shuffle(all_runs)  # folder order says nothing about the configuration
    mapping = {}
    for (case, config, run), number in zip(all_runs, names):
        folder = judge_dir / f"article-{number}"
        folder.mkdir(parents=True)
        for f in (run / "outputs").iterdir():
            shutil.copy(f, folder / f.name)
        (folder / "checks.json").write_text(json.dumps(judged_checks(case), indent=2) + "\n")
        shutil.copy(PROMPT, folder / "judge-prompt.md")
        mapping[folder.name] = [case, config]
    (judge_dir / "mapping.json").write_text(json.dumps(mapping, indent=2) + "\n")
    print(f"{len(mapping)} folders in {judge_dir}; judge each with its judge-prompt.md")


def merge(workspace, judge_dir):
    mapping = json.loads((judge_dir / "mapping.json").read_text())
    for folder, (case, config) in sorted(mapping.items()):
        run = workspace / case / config
        expectations = json.loads((run / "code_grades.json").read_text())
        reply_path = run / "outputs" / "reply.md"
        output = flat((run / "outputs" / "article.md").read_text() + " " + (reply_path.read_text() if reply_path.exists() else ""))
        for verdict in json.loads((judge_dir / folder / "judged.json").read_text()):
            quotes = [flat(q) for q in verdict.get("evidence", []) if q]
            # A PASS must rest on at least one quote from the output; judges may also quote the code or facts.
            grounded = any(q[:120] in output for q in quotes)
            passed = verdict["verdict"] == "PASS" and grounded
            note = " No quote from the output supports this PASS." if verdict["verdict"] == "PASS" and not grounded else ""
            expectations.append({"text": verdict.get("check", verdict["id"]), "passed": passed,
                                 "evidence": f"[{verdict['verdict']}] {verdict.get('reasoning', '')}{note}"[:900]})
        passed = sum(e["passed"] for e in expectations)
        (run / "grading.json").write_text(json.dumps({
            "expectations": expectations,
            "summary": {"passed": passed, "failed": len(expectations) - passed, "total": len(expectations),
                        "pass_rate": round(passed / len(expectations), 2)},
        }, indent=2) + "\n")
        print(case, config, f"{passed}/{len(expectations)}")


def main(argv):
    if len(argv) < 3 or argv[1] not in ("code", "blind", "merge"):
        print(__doc__)
        return 2
    workspace = Path(argv[2]).resolve()
    if argv[1] == "code":
        code(workspace)
    elif len(argv) < 4:
        print(__doc__)
        return 2
    elif argv[1] == "blind":
        blind(workspace, Path(argv[3]).resolve())
    else:
        merge(workspace, Path(argv[3]).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
