"""Reads what the reviewer rounds wrote under ## Reviews."""
import re
from collections import Counter

from pr_body import REPORTS, cases, section, table, tables

ROUND_COLUMNS = ["Round", "Commit", "Verdict", "New findings", "Still open"]
ISSUE_COLUMNS = ["ID", "Round", "Finding", "Status"]
WHY_COLUMNS = ["Skill", "Verdict", "Why"]
ENTRY_COLUMNS = ["Entry", "Verdict", "Why"]
CLOSED = re.compile(r"FIXED(?! \(unverified)|DROPPED \(user OK \d{4}-\d{2}-\d{2}\)")
LONGEST_SENTENCE = 25   # words, from the customer-docs skill
CODE = re.compile(r"`|\w\.[a-z]|\bfiles? (was |were |is |are )?changed|\bchanged files?", re.I)


def issues(reviews):
    """The findings, by column name. The table can have more columns."""
    return [row for rows in tables(reviews) for row in rows if set(ISSUE_COLUMNS) <= set(row)]


def judge_rounds(proof, reviews):
    """What is wrong with the review rounds, or an empty string."""
    said = re.match(r"(\d+) rounds?, PASS\b", proof)
    if not said:
        return 'start the proof with the number of rounds: "Used: 2 rounds, PASS"'
    rounds = table(reviews, ROUND_COLUMNS)
    if not rounds:
        return f"## Reviews needs a table with the columns {', '.join(ROUND_COLUMNS)}"
    if [row[0] for row in rounds] != [str(number) for number in range(1, int(said[1]) + 1)]:
        return f"says {said[1]} rounds, but the table in ## Reviews does not have rounds 1 to {said[1]}"
    if rounds[-1][2:5] != ["PASS", "0", "0"]:
        return f"round {said[1]} must be PASS with 0 new findings and 0 still open"
    found = issues(reviews)
    if any(row[3] != "0" for row in rounds) and not found:
        return f"## Reviews needs a table of the findings with the columns {', '.join(ISSUE_COLUMNS)}"
    open_ones = [issue["ID"] for issue in found if not CLOSED.match(issue["Status"])]
    return f"{', '.join(open_ones)} must be FIXED and verified by a later round, or DROPPED (user OK YYYY-MM-DD)" if open_ones else ""


def reviewer_row(name, rows, claims=1):
    """The reviewer's row on this name. Where several entries share a name, a failed one counts first, and a pass counts once each has its row."""
    found = [row for row in rows if row[0].removeprefix("sdlc:") == name]
    return next((row for row in found if row[1] != "PASS"), found[0] if found and len(found) >= claims else None)


def judge_why(name, reviews, columns, claims=1):
    """The reviewer's verdict on one skill or one entry of a report, and the reason in plain words."""
    row = reviewer_row(name, table(reviews, columns), claims)
    if not row:
        return "MISSING", f"the reviewer has not said why this passes: add its row to a table with the columns {', '.join(columns)} under ## Reviews"
    verdict, why = row[1:3]
    if verdict != "PASS":
        return "MISSING", f"the reviewer says {verdict or 'nothing'}: {why}"
    sentences = [sentence.split() for sentence in re.split(r"[.!?](?:\s+|$)", why) if sentence]
    if sum(map(len, sentences)) < 5:
        return "MISSING", "the reviewer's reason must be a full sentence that says why it passes"
    if CODE.search(why) or max(map(len, sentences)) > LONGEST_SENTENCE:
        return "MISSING", f"the reviewer's reason must be in plain words: no code or file names, and at most {LONGEST_SENTENCE} words in a sentence"
    return "PASS", why


def judge_entries(body):
    """The requirements and journeys that have not passed, and whatever the author calls passed and the reviewer has not, or an empty string."""
    failed = [case.name for report in ("Requirements", "Journeys") for case in cases(body, report) if case.outcome in ("failed", "unclear")]
    if failed:
        return f"{', '.join(failed)} did not pass: each requirement and journey must say PASS or NOT IN SCOPE"
    claims = Counter(case.name for report in REPORTS for case in cases(body, report) if case.outcome == "passed")
    judged = {name: judge_why(name, section(body, "Reviews"), ENTRY_COLUMNS, count) for name, count in claims.items()}
    open_ones = {name: detail for name, (verdict, detail) in judged.items() if verdict != "PASS"}
    return f"{', '.join(open_ones)}: {next(iter(open_ones.values()))}" if open_ones else ""
