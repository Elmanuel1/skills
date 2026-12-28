"""The triggers in rules.toml: which change calls for which skill."""
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Rule:
    skill: str
    why: str
    path: str                # the changed file's path
    line: str = ""           # a changed line; empty: any change to the file
    sign: str = "+"          # which changed lines count: "+" added, "-" removed, "+-" both
    title: str = ""          # the pull request's title
    status: str = ""         # added, modified, removed or renamed; empty: any
    tests: bool = False      # also look at test files
    feature: bool = False    # the proof names a Gherkin file that exists
    design: bool = False     # the description opens with a link to the design pull request
    section: str = ""        # the PR section that must back up "Used"
    rounds: bool = False     # the proof starts with "<n> rounds, PASS" and that section has the table of rounds
    verdict: str = ""        # finds the verdicts in that section; the last one found must be a pass
    evidence: str = ""       # what each passed requirement shows: "screenshot" or "api"
    rejects: str = ""        # what that section must not say

    def matches(self, title, file, is_test):
        if is_test and not self.tests:
            return False
        if not re.search(self.path, file["filename"]) or not re.search(self.title, title, re.I):
            return False
        if self.status not in ("", file["status"]):
            return False
        if not self.line:
            return True
        # GitHub leaves out the patch of a very large file: assume the line is there.
        if file.get("patch") is None:
            return file.get("changes", 0) > 0
        return any(re.search(self.line, l[1:]) for l in file["patch"].splitlines() if l.startswith(tuple(self.sign)))


def load_rules(path=Path(__file__).parent / "rules.toml"):
    config = tomllib.loads(path.read_text())
    return config, [Rule(**rule) for rule in config["rule"]]


def triggered(config, rules, title, files):
    """Each skill the change calls for, with the rules that call for it."""
    needed = {}
    for file in files:
        is_test = bool(re.search(config["tests"], file["filename"]))
        for rule in rules:
            if rule.matches(title, file, is_test) and rule not in needed.setdefault(rule.skill, []):
                needed[rule.skill].append(rule)
    return {skill: reasons for skill, reasons in needed.items() if reasons}
