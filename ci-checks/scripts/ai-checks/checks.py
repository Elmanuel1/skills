"""One kind of change per pull request, the requirements it meets, the documents of a plan, the commit the reviewer saw last, and their result for each check."""
import re
from dataclasses import dataclass
from pathlib import Path

import evidence
from pr_body import EMPTY, ID, USER_OK, cases, outcome, requirement, section, table, tables
from reviews import ROUND_COLUMNS

ROOT = Path(__file__).parent.parent.parent
REQUIREMENT = re.compile(rf"^[|*-]\W*{ID}\b.*\bshall\b", re.M)  # a row of a table, or an item of a list
NOT_NEEDED = re.compile(r"\W*(not applicable|n/?a)\b", re.I)
ONE_KIND = "One kind of change"
LATEST = "Latest commit"
REQUIREMENTS = "Requirements met"
COLUMNS = ["Check", "Result", "Detail"]


@dataclass(frozen=True)
class Check:
    name: str
    verdict: str             # OK, MISSING, or SKIPPED when it does not apply to the change
    detail: str


def worst(answers):
    """Of two rows for one check, the one that counts: a failed or open one, then one that does not apply, then a pass."""
    return max(answers, key=lambda answer: 0 if outcome(answer[0]) == "passed" else 1 if NOT_NEEDED.match(answer[0]) else 2)


def judge_kinds(found, answers):
    result, detail = worst(answers) if answers else ("PASS", "")
    if outcome(result) != "passed" and not NOT_NEEDED.match(result):
        return Check(ONE_KIND, "MISSING", f"the result is {result or 'empty'}, and it must be PASS")
    if len(found) > 1 and NOT_NEEDED.match(result) and USER_OK.search(detail) and not EMPTY.fullmatch(USER_OK.sub("", detail).strip()):
        return Check(ONE_KIND, "SKIPPED", detail)
    if len(found) > 1:
        return Check(ONE_KIND, "MISSING", f"this pull request holds {' and '.join(found)}: open one for each")
    return Check(ONE_KIND, "OK", f"only {found[0]}" if found else "no spec and no feature")


def judge_plans(config, names, root):
    """Each plan the change touches holds its requirements, in sentences that say "shall", and the decision behind it."""
    plans = sorted({found[0] for name in names if (found := re.match(config["plans"], name)) and (root / found[0]).is_dir()})
    if not plans:
        return []
    gaps = [f"{plan}requirements.md needs at least one numbered requirement that says what the system shall do" for plan in plans
            if not (root / plan / "requirements.md").is_file() or not REQUIREMENT.search((root / plan / "requirements.md").read_text())]
    gaps += [f"{plan}adr/ needs the decision record" for plan in plans if not any((root / plan / "adr").glob("*.md"))]
    return [Check("Requirements and ADR", "MISSING" if gaps else "OK", "; ".join(gaps) or "the plan has both")]


def judge_check(name, answers, must_pass):
    if not answers:
        return Check(name, "MISSING", f"no result: add its row to the table {', '.join(COLUMNS)} under ## Reviews")
    result, detail = worst(answers)
    if outcome(result) == "passed":
        return Check(name, "OK", detail)
    not_needed = NOT_NEEDED.match(result)
    if not not_needed:
        return Check(name, "MISSING", f"the result is {result or 'empty'}, and it must be PASS")
    if must_pass:
        return Check(name, "MISSING", f"says {result}, but this kind of change needs it to pass")
    # The reason can follow in the same cell: "not applicable, no code".
    why = result[not_needed.end():].strip(" ,:;.()-") if EMPTY.fullmatch(detail) else detail
    return Check(name, "MISSING", "says it does not apply, but not why") if EMPTY.fullmatch(why) else Check(name, "SKIPPED", why)


def judge_latest(body, head):
    """A push after the last round has not been reviewed. With no rounds to read, the review skill already says so."""
    rounds = table(section(body, "Reviews"), ROUND_COLUMNS)
    if not rounds:
        return []
    number, commit = rounds[-1][:2]
    # Git shortens a commit to 7 characters or more.
    if re.fullmatch(r"[0-9a-f]{7,40}", commit.lower()) and head.startswith(commit.lower()):
        return [Check(LATEST, "OK", f"round {number} reviewed the latest commit, {commit}")]
    return [Check(LATEST, "MISSING", f"the last round must review the latest commit, {head[:7]}, but round {number} says {commit or 'nothing'}: run one more")]


def kinds(config, files):
    """The kinds of change, and the files that decide them. Tests belong to any kind."""
    names = [file["filename"] for file in files if not re.search(config["tests"], file["filename"])]
    return [kind for kind, path in config["kinds"].items() if any(re.search(path, name) for name in names)], names


def needs_requirement(config, files, proofs):
    """The review skill's script asks this too, before the pull request opens."""
    return bool(proofs or set(config["requirements"]) & set(kinds(config, files)[0]))


def judge_requirements(config, files, body, proofs):
    """What the change must do, and the proof of it. Skipping a skill, such as the deploy, does not skip this."""
    if not needs_requirement(config, files, proofs):
        return []
    passed = [case for case in cases(body, "Requirements") if case.outcome == "passed"]
    unread = [f'"{case.name}"' for case in passed if not requirement(case.record)]
    if unread:
        return [Check(REQUIREMENTS, "MISSING", f"give each row the ID of one requirement and nothing else, or put the words after a colon, such as \"ORD-1: the order locks\". Now: {', '.join(unread)}")]
    met = [case.name for case in passed]
    if not met:
        return [Check(REQUIREMENTS, "MISSING", "## Requirements needs a table with the ID of each requirement this change meets, one to a row, and its Result, PASS. "
                                               'If no plan has one, write it there: "ORD-1", "The app shall ..."')]
    bare = [gap for kind in sorted(proofs) for gap in evidence.missing(body, kind)]
    if bare:
        return [Check(REQUIREMENTS, "MISSING", f"add {' and '.join(bare)}, under \"### <ID>: <what it shows>\" in ## Staging verification")]
    return [Check(REQUIREMENTS, "OK", f"meets {', '.join(met)}")]


def judge_checks(config, files, body, reviewed, root=ROOT):
    """Every check a reviewed change answers. A change nobody has to review only has to be of one kind."""
    found, names = kinds(config, files)
    # One row can answer several checks: "code-design, sql-transactions".
    rows = [(name.strip("`"), (row["Result"], row.get("Detail", "")))
            for rows in tables(section(body, "Reviews")) for row in rows if {"Check", "Result"} <= set(row) for name in row["Check"].split(", ")]
    results = [judge_kinds(found, [answer for name, answer in rows if name.lower() == ONE_KIND.lower()]), *judge_plans(config, names, root)]
    if not reviewed:
        return results
    listed = {name.lower(): name for name in [name for name, _ in rows if name.lower() != ONE_KIND.lower()] + config["checks"]["all"]}
    needed = {name for kind in found for name in config["checks"].get(kind, [])}
    return [*results, *(judge_check(name, [answer for row, answer in rows if row.lower() == key], name in needed)
                       for key, name in listed.items())]
