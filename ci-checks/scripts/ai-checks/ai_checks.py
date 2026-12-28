#!/usr/bin/env python3
"""Checks what a pull request's description says was done: each skill it needs, each review check, one kind of change.

It runs no AI. It reads the verdicts the reviewer gave, and fails until every one is a pass.

Usage: ai_checks.py <event.json> <files.json> <body.html> <artifact.json>
  event.json: the GitHub pull_request event; files.json: the pull request's files from the GitHub API;
  body.html: the description as GitHub renders it, which holds the addresses of its screenshots and videos;
  artifact.json: written here, the request that publishes the status page (page.py) to the Artifacts tab.
Prints one GitHub message per gap and a Markdown report to GITHUB_STEP_SUMMARY. Exits 1 on a gap, on a
draft too.
The triggers are in rules.toml beside this file.
"""
import json
import os
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import evidence
import page
from checks import judge_checks, judge_latest, judge_requirements
from pr_body import EMPTY, REPORTS, USER_OK, cases, clean, heading, section, table
from reviews import WHY_COLUMNS, judge_entries, judge_rounds, judge_why
from rules import Rule, load_rules, triggered  # noqa: F401

ROOT = Path(__file__).parent.parent.parent
DESIGN = re.compile(r"\s*(?:## Summary\s+)?\**Design:\**\s*(?:\[[^\]]*\]\(|<)?(https://github\.com/[\w.-]+/[\w.-]+/pull/\d+|(?:[\w.-]+/[\w.-]+)?#\d+)", re.I)
VERDICT_ICONS = {"OK": "✅", "SKIPPED": "➖", "MISSING": "⚠️", "ASK": "🙋", "REVIEW": "👀"}
SKILL_COLUMNS = ["Skill", "Why it applies", "Result"]
TEMPLATE = f"| {' | '.join(SKILL_COLUMNS)} |\n|---|---|---|"


@dataclass(frozen=True)
class Finding:
    skill: str
    verdict: str             # OK, MISSING, ASK (the user decides) or REVIEW (a reviewer judges the reason)
    detail: str
    why: str = ""            # the reviewer's reason, in plain words


def skill_rows(body):
    return {row[0].removeprefix("sdlc:"): row[2] for row in table(section(body, "Skills")) if len(row) >= 3}


def judge_used(proof, body, reasons):
    if EMPTY.fullmatch(proof):
        return "MISSING", "says used but names no proof"
    for rule in reasons:
        if rule.feature and not any((ROOT / path).is_file() for path in re.findall(r"e2e/features/[\w./-]+\.feature", proof)):
            return "MISSING", f"{rule.why}: name its Gherkin file in e2e/features"
        if rule.design and not DESIGN.match(body):
            return "MISSING", 'the description must open with its design: "Design: <link to the design pull request>"'
        text = section(body, rule.section) if rule.section else ""
        if rule.section and EMPTY.fullmatch(text.strip()):
            return "MISSING", f"says used, but there is nothing under ## {rule.section}"
        found = cases(body, rule.section) if rule.section in REPORTS else []
        if rule.section == "Tests" and not found:
            return "MISSING", "## Tests needs a table with the columns Test, What it proves, Result"
        said = re.search(rule.verdict, text) if rule.verdict else None
        summed_up = said and said["opening"] is not None and said["verdict"] in ("PASS", "APPROVE")
        # Where the opening line sums the section up, a case that failed and was fixed stays in its table.
        open_ones = [] if summed_up else [case.name for case in found if case.outcome in ("failed", "unclear")]
        if open_ones:
            return "MISSING", f"says used, but under ## {rule.section} these do not read as passed: {', '.join(open_ones)}. A result opens with PASS, FAIL, NOT TESTED or NOT IN SCOPE"
        gap = judge_rounds(proof, text) or judge_entries(body) if rule.rounds else ""
        if gap:
            return "MISSING", gap
        passed = said["verdict"] in ("PASS", "APPROVE") if said else any(case.outcome == "passed" for case in found)
        if rule.verdict and not passed:
            return "MISSING", f"says used, but ## {rule.section} does not show a pass"
        if rule.rejects and re.search(rule.rejects, evidence.verdicts_only(text, heading(body))):
            return "MISSING", f"says used, but ## {rule.section} has a case that failed or was not verified"
    return "OK", proof


def judge_skipped(skill, reason, config, high_stakes):
    if EMPTY.fullmatch(USER_OK.sub("", reason).strip()):
        return "MISSING", "gives no reason"
    if (skill in config["required"] or high_stakes) and not USER_OK.search(reason):
        return "ASK", 'skipping this needs the user: do it, or add "(user OK YYYY-MM-DD)" once they agree'
    return "REVIEW", reason


def judge(skill, result, body, config, reasons, high_stakes):
    used = re.fullmatch(r"used:(.*)", result, re.I)
    if used:
        return Finding(skill, *judge_used(used[1].strip(), body, reasons))
    skipped = re.fullmatch(r"not used:(.*)", result, re.I)
    if skipped:
        return Finding(skill, *judge_skipped(skill, skipped[1].strip(), config, high_stakes))
    if re.match(r"pending\b", result, re.I):
        return Finding(skill, "MISSING", 'still pending: finish it, then write "Used: <proof>"')
    return Finding(skill, "MISSING", 'the result must start with "Used:" or "Not used:"')


def why(reasons):
    return "; ".join(dict.fromkeys(rule.why for rule in reasons))


def check(config, rules, title, body, files):
    needed, rows = triggered(config, rules, title, files), skill_rows(body)
    # Where no review is called for, only the user can judge the reason for a skip.
    high_stakes = "review" not in needed or any(re.search(config["risky_paths"], f["filename"]) for f in files)
    findings = [judge(skill, rows[skill], body, config, reasons, high_stakes) if skill in rows
                else Finding(skill, "MISSING", f"no row in ## Skills. It covers {why(reasons)}")
                for skill, reasons in needed.items()]
    # Skills the change does not call for, but the author used or still has to.
    findings += [judge(skill, result, body, config, [rule for rule in rules if rule.skill == skill and rule.section], high_stakes) for skill, result in rows.items()
                 if skill not in needed and result.lower().startswith(("used:", "pending"))]
    # A change with no reviewer rounds has nobody to explain it.
    if "review" in needed:
        findings = [explain(finding, section(body, "Reviews")) for finding in findings]
    return needed, findings


def explain(finding, reviews):
    if finding.verdict in ("MISSING", "ASK"):
        return finding
    if finding.skill == "review" and finding.verdict == "REVIEW":
        return replace(finding, why=finding.detail)
    if finding.skill == "review":
        return replace(finding, why=f"The last of {finding.detail.split(',')[0]} found nothing to fix, and nothing from earlier rounds is still open.")
    verdict, why = judge_why(finding.skill, reviews, WHY_COLUMNS)
    return replace(finding, why=why) if verdict == "PASS" else Finding(finding.skill, verdict, why)


def report(needed, findings, checks, body):
    open_count = len(gaps([*findings, *checks]))
    callout = ["> [!WARNING]", f"> {open_count} of {len(findings) + len(checks)} skills and checks need attention."] if open_count else \
        ["> [!TIP]", f"> All {len(findings)} skills and {len(checks)} checks pass."]
    lines = ["## Skills", "", *callout, "", "| Skill | Verdict | Detail |", "|---|---|---|"]
    lines += [f"| {f.skill} | {VERDICT_ICONS[f.verdict]} {f.verdict} | {f.why or f.detail} |" for f in findings]
    lines += ["", "## Checks", "", "| Check | Verdict | Detail |", "|---|---|---|"]
    lines += [f"| {check.name} | {VERDICT_ICONS[check.verdict]} {check.verdict} | {check.detail} |" for check in checks]
    absent = [skill for skill in needed if skill not in skill_rows(body)]
    if absent:
        rows = [f"| {skill} | {why(needed[skill])} | Used: |" for skill in absent]
        # A second "## Skills" table would not be read.
        heading = [] if re.search(r"^## Skills\b", body, re.M) else ["## Skills"]
        template = [] if re.search(r"^\s*\|", section(body, "Skills"), re.M) else [TEMPLATE]
        place = "the ## Skills section" if not heading else "the description"
        lines += ["", f'Add to {place}, with "Used: <proof>" or "Not used: <reason>":', "", "```markdown", *heading, *template, *rows, "```"]
    return "\n".join(lines) + "\n"


def gaps(results):
    return [result for result in results if result.verdict in ("MISSING", "ASK")]


def message(name, detail):
    text = f"{name}: {detail}".replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return f"::error title=ai-checks::{text}"


def main(event_path, files_path, html_path, artifact_path):
    pull_request = json.loads(Path(event_path).read_text())["pull_request"]
    files = json.loads(Path(files_path).read_text())
    config, rules = load_rules()
    body = clean(pull_request["body"])
    needed, findings = check(config, rules, pull_request["title"], body, files)
    reviewed = any(finding.skill == "review" and finding.verdict != "REVIEW" for finding in findings)
    proofs = {rule.evidence for rule in rules if rule.evidence and rule.skill in {finding.skill for finding in findings}}
    checks = [*judge_checks(config, files, body, reviewed), *judge_requirements(config, files, body, proofs), *(judge_latest(body, pull_request["head"]["sha"]) if reviewed else [])]
    text = report(needed, findings, checks, body)
    with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a") as summary:
        summary.write(text)
    print(text)
    Path(artifact_path).write_text(json.dumps({
        "type": "embedded_html", "commit_oid": pull_request["head"]["sha"],
        "body": page.render(pull_request["title"], (DESIGN.match(body) or ["", ""])[1], needed, findings, checks, body, evidence.attachments(Path(html_path).read_text()))}))
    open_ones = [(finding.skill, finding.detail) for finding in gaps(findings)] + [(check.name, check.detail) for check in gaps(checks)]
    for name, detail in open_ones:
        print(message(name, detail))
    return 1 if open_ones else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
