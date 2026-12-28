#!/usr/bin/env python3
"""Check the SDLC skills against the Agent Skills spec (agentskills.io, used by skills.sh) and the wiring around them.

Free and offline: no model calls. Fails (exit 1) on any finding.

Per skill (every sdlc skill in this folder):
  - SKILL.md frontmatter has only spec fields; name is 1-64 chars of a-z, 0-9 and single hyphens, and matches the
    folder; description is 1-1024 chars; compatibility is at most 500 chars; metadata maps strings to strings
  - SKILL.md is under 500 lines
  - every relative Markdown link in SKILL.md and in references/*.md resolves, and SKILL.md links a .md at most one level deep
  - a stage skill (sdlc, design, build, test, review) has metadata.version (semver) and no em dashes in SKILL.md
Wiring:
  - no instruction file (every .md in these skills; with --repo, that repo's CLAUDE.md, AGENTS.md, .claude/agents,
    .claude/commands, .claude/settings.json and .claude/skills) names a removed skill as a skill
  - no .md in these skills names a `x` skill that is not in this folder
  - every file of these skills is tracked by git, when the folder is a git checkout, so a .gitignore rule cannot drop
    one from the PR
Versions:
  - an eval result saved for the current version passes: sdlc/evals/results/<v>/trigger.json (every query passed) and
    review/evals/results/<v>/script-checks.txt and reviewer-round.txt ("<n> passed, 0 failed"); run_evals.sh writes
    them. One that was never run is a note, not a finding, since two of them cost money

Usage: python3 validate_skills.py [--repo <repo checkout>]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
STAGE_SKILLS = ["sdlc", "design", "build", "test", "review"]
PUBLISHED = STAGE_SKILLS + [
    "security", "ci-checks", "pr-body", "ci-triage", "conflict-resolve", "after-merge", "reconcile-changes", "handoff",
    "ship-first", "stack-status", "pm-brief", "large-files", "customer-docs", "tech-writing-style",
    "synthesize-tech-docs", "no-em-dashes", "grill-me", "design-to-prd", "prd-to-features"]
# Skills that are not in this folder: pdf ships with Claude, stage-testing stands for the repo's own.
OTHER_SKILLS = {"pdf", "stage-testing"}
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(([^)#\s]+)(#[^)]*)?\)")
REMOVED = ["test-unit", "test-integration", "fix-tests", "unit-test-writer", "code-design", "sql-transactions",
           "flyway-migration", "gradle-deps", "typescript-best-practices", "terraform-style-guide", "terraform-skill",
           "workers-best-practices", "durable-objects", "wrangler", "plan-audit", "diagnose-before-patch", "sdd"]
# A removed name used as a skill: "`x` skill", "the x skill", "skills/x/", "/x" as a command, "load x".
SKILL_USE = [r"`{n}` skill", r"\b{n} skill\b", r"skills/{n}/", r"load (the )?`?{n}`?\b", r"invoke `?/{n}\b"]
NAMED_SKILL = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)*)` skill\b")


def is_string(value):
    """True when YAML reads the value as a string: quoted, or not a number, a boolean, null, a list or a map."""
    if value[:1] in ('"', "'"):
        return len(value) > 1 and value[-1] == value[0]
    if re.search(r":\s|\s#", value) or value[:1] in ("[", "{", "&", "*", "!", "%", "@", "`"):
        return False
    return not re.fullmatch(r"(?i)|~|null|true|false|yes|no|on|off|[-+]?[\d.][\d._]*(e[-+]?\d+)?|\d{4}-\d\d-\d\d", value)


def frontmatter(text):
    """The top-level fields as written, the metadata lines, and the body; None for the fields without a frontmatter."""
    if not text.startswith("---\n") or "\n---" not in text[4:]:
        return None, [], text
    end = text.index("\n---", 4)
    fields, nested, key = {}, [], None
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            fields[key] = m.group(2).strip()
        elif key == "metadata" and line.strip():
            nested.append(line)
        elif key and line.startswith((" ", "\t")):
            fields[key] = (fields[key] + " " + line.strip()).strip()
    return fields, nested, text[end + 4:]


def check_strings(name, fields, nested, findings):
    for key in ("name", "description", "license", "compatibility"):
        value = fields.get(key)
        if value and value[:1] not in (">", "|") and not is_string(value):
            findings.append(f"{name}: frontmatter '{key}' is not a YAML string (quote it)")
    if fields.get("metadata"):
        findings.append(f"{name}: metadata is not a map")
    for line in nested:
        m = re.match(r"^\s+(\S[^:]*):\s+(.+)$", line)
        if not m or not is_string(m.group(2).strip()):
            findings.append(f"{name}: metadata line '{line.strip()}' does not map a string to a string")


def plain(value):
    value = re.sub(r"^[>|][-+]?\s*", "", value)
    return value[1:-1] if value[:1] in ('"', "'") and value[-1:] == value[:1] else value


def links(path):
    for target, _ in LINK_RE.findall(path.read_text()):
        if re.match(r"^[a-z]+:", target) or target.startswith("/"):
            continue
        if "/" not in target and "." not in target.strip("."):
            continue  # a placeholder in example text, such as (url) or (...)
        yield target


def check_skill(folder, findings):
    skill = folder / "SKILL.md"
    if not skill.is_file():
        findings.append(f"{folder.name}: no SKILL.md at {skill}")
        return
    text = skill.read_text()
    fields, nested, _ = frontmatter(text)
    if fields is None:
        findings.append(f"{folder.name}: SKILL.md has no frontmatter")
        return
    for extra in sorted(set(fields) - SPEC_FIELDS):
        findings.append(f"{folder.name}: frontmatter field '{extra}' is not in the spec")
    check_strings(folder.name, fields, nested, findings)
    name, desc = plain(fields.get("name", "")), plain(fields.get("description", ""))
    if folder.name in STAGE_SKILLS and not version(folder):
        findings.append(f"{folder.name}: no metadata.version (semver) in the frontmatter")
    if not (1 <= len(name) <= 64 and NAME_RE.match(name)):
        findings.append(f"{folder.name}: name '{name}' breaks the spec's name rule")
    if name != folder.name:
        findings.append(f"{folder.name}: name '{name}' does not match its folder")
    if not 1 <= len(desc) <= 1024:
        findings.append(f"{folder.name}: description is {len(desc)} chars (1-1024)")
    if len(plain(fields.get("compatibility", ""))) > 500:
        findings.append(f"{folder.name}: compatibility is over 500 chars")
    lines = len(text.splitlines())
    if lines >= 500:
        findings.append(f"{folder.name}: SKILL.md is {lines} lines (keep under 500)")
    if folder.name in STAGE_SKILLS and "—" in text:
        findings.append(f"{folder.name}: SKILL.md has an em dash")
    for target in links(skill):
        if target.endswith(".md") and target.count("/") > 1:
            findings.append(f"{folder.name}: SKILL.md link {target} is more than one level deep")
        if not (folder / target).exists():
            findings.append(f"{folder.name}: SKILL.md links {target}, which does not exist")
    for ref in sorted((folder / "references").glob("*.md")):
        for target in links(ref):
            if not (ref.parent / target).exists():
                findings.append(f"{folder.name}: references/{ref.name} links {target}, which does not exist")


def skill_files():
    return [f for s in PUBLISHED for f in sorted((SKILLS / s).rglob("*.md"))]


def instruction_files(repo):
    files = skill_files()
    if repo:
        files += [repo / "CLAUDE.md", repo / "AGENTS.md", repo / ".claude/settings.json"]
        files += sorted((repo / ".claude/agents").glob("*.md")) + sorted((repo / ".claude/commands").glob("*.md"))
        files += sorted((repo / ".claude/skills").rglob("*.md"))
    return [f for f in dict.fromkeys(files) if f.is_file()]


def check_wiring(repo, findings):
    for f in instruction_files(repo):
        # A third-party attribution names the upstream skill on purpose.
        text = "\n".join(l for l in f.read_text(errors="ignore").split("\n") if not l.startswith("Adapted from"))
        for n in REMOVED:
            for pattern in SKILL_USE:
                if re.search(pattern.format(n=re.escape(n)), text):
                    findings.append(f"{f}: names removed skill '{n}' as a skill")
                    break
    for f in skill_files():
        for n in sorted(set(NAMED_SKILL.findall(f.read_text(errors="ignore"))) - OTHER_SKILLS - set(REMOVED)):
            if not (SKILLS / n / "SKILL.md").is_file():
                findings.append(f"{f}: names the '{n}' skill, which is not in {SKILLS}")


def check_tracked(findings):
    top = subprocess.run(["git", "-C", str(SKILLS), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode:
        return  # an installed copy, not a checkout
    listed = subprocess.run(["git", "-C", str(SKILLS), "ls-files", "--full-name", "."], capture_output=True, text=True)
    tracked = set(listed.stdout.split("\n"))
    for f in sorted(f for s in PUBLISHED for f in (SKILLS / s).rglob("*")):
        rel = str(f.relative_to(Path(top.stdout.strip()).resolve()))
        skipped = f.name == ".DS_Store" or "__pycache__" in f.parts or "results" in f.parts
        if f.is_file() and not skipped and rel not in tracked:
            findings.append(f"{rel}: not tracked by git (gitignored or never added), so the PR does not carry it")


def version(folder):
    m = re.search(r'^  version: "(\d+\.\d+\.\d+)"$', (folder / "SKILL.md").read_text(), re.M)
    return m.group(1) if m else None


def passed_count_file(path):
    last = path.read_text().strip().split("\n")[-1]
    if not re.match(r"^\d+ passed, 0 failed$", last):
        return f"{path} does not pass: {last}"
    return None


def check_results(findings, notes):
    sdlc, review = SKILLS / "sdlc", SKILLS / "review"
    trigger = sdlc / "evals/results" / str(version(sdlc)) / "trigger.json"
    if not trigger.is_file():
        notes.append(f"no trigger eval result for sdlc {version(sdlc)}: run_evals.sh --paid writes it")
    else:
        failed = [r["number"] for r in json.loads(trigger.read_text()) if not r["passed"]]
        if failed:
            findings.append(f"{trigger}: queries {failed} fail")
    for name in ("script-checks.txt", "reviewer-round.txt"):
        path = review / "evals/results" / str(version(review)) / name
        if not path.is_file():
            notes.append(f"no {name} result for review {version(review)}: run_evals.sh writes it")
            continue
        problem = passed_count_file(path)
        if problem:
            findings.append(problem)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, help="also check this repo's own instruction files")
    repo = parser.parse_args().repo
    repo = repo.expanduser().resolve() if repo else None
    findings, notes = [], []
    for s in PUBLISHED:
        check_skill(SKILLS / s, findings)
    check_wiring(repo, findings)
    check_tracked(findings)
    check_results(findings, notes)
    for n in notes:
        print(f"note {n}")
    for f in findings:
        print(f"FAIL {f}")
    print(f"{len(PUBLISHED)} skills checked, {len(findings)} findings")
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()
