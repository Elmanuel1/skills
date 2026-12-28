"""PR title and description checks for the review stage.

  pr_text_check.py check <repo> <base> <title> <body-file>   prints one line per rule the PR text breaks
"""
import itertools
import os
import re
import subprocess
import sys


def pr_text(title, body_path):
    with open(os.path.expanduser(body_path)) as body_file:
        return title + '\n' + body_file.read()


def passed(status):
    return re.match(r'\W*PASS', status.upper()) is not None


HEADING = re.compile(r'(#{2,3})\s+(.+?)\s*$')


def sections(text):
    found = {}
    open_headings = []
    for line in text.split('\n'):
        heading = HEADING.match(line)
        if heading:
            level = len(heading.group(1))
            open_headings = [(depth, name) for depth, name in open_headings if depth < level]
            for _, name in open_headings:
                found[name].append(line)
            current = heading.group(2).lower()
            found[current] = []
            open_headings.append((level, current))
            continue
        for _, name in open_headings:
            found[name].append(line)
    return found


def section(found, prefix):
    return next((lines for name, lines in found.items() if name.startswith(prefix)), None)


def own_lines(lines):
    return list(itertools.takewhile(lambda line: not HEADING.match(line), lines))


def cells(row):
    return [cell.strip() for cell in row.strip().strip('|').split('|')]


def requirement_rows(lines):
    rows = [line for line in lines if line.strip().startswith('|')]
    if len(rows) < 2:
        return None, []
    return cells(rows[0]), [cells(row) for row in rows[2:]]


def column(header, pattern):
    return next((i for i, name in enumerate(header) if re.search(pattern, name, re.I)), None)


def requirements_issues(found, text):
    lines = section(found, 'requirements')
    if lines is None:
        if re.search(r'^[-*\s]*requirements:\s*\S', text, re.I | re.M):
            return []
        return ['no "## Requirements" table (or the line "Requirements: none apply" and why) (CLAUDE.md, Pull Requests and Deploys)']
    header, rows = requirement_rows(own_lines(lines))
    if header is None and re.search(r'^[-*\s]*(requirements:\s*)?none appl(y|ies)[^\w\n]+\w', '\n'.join(lines), re.I | re.M):
        return []
    if header is None:
        return ['"## Requirements" has no table: one row per ID with Status, Met at and Proved by']
    status_col = column(header, r'status|result')
    met_col = column(header, r'met|where')
    test_col = column(header, r'prov|test')
    missing = [name for name, col in (('Status', status_col), ('Met at', met_col), ('Proved by', test_col)) if col is None]
    if missing:
        return ['the Requirements table has no %s column' % ', '.join(missing)]
    issues = []
    for row in rows:
        if len(row) <= max(status_col, met_col, test_col):
            continue
        status = row[status_col].upper()
        if re.match(r'\W*PENDING\W*:\W*\w', status):
            continue
        if not re.fullmatch(r'\**(PASS|FAIL|NOT IN (SCOPE|THIS PR))\**(\s*\(SPEC FOLLOWS:.*\))?', status.strip()):
            issues.append('Requirements row %s: status must be exactly one of PASS, FAIL, NOT IN SCOPE or Pending: <what is left>' % row[0])
            continue
        if not passed(status):
            continue
        if not row[met_col]:
            issues.append('Requirements row %s is PASS but says nowhere where it is met' % row[0])
        if not row[test_col]:
            issues.append('Requirements row %s is PASS but names no test' % row[0])
    return issues


def changed_files(repo, base):
    return git(repo, 'diff', '--name-only', 'origin/%s...HEAD' % base).split('\n')


def changes_code(names):
    return any(re.search(r'(^|/)src/main/|(^|/)(flyway|db/migration)/.*\.sql$', name) or SPEC_FILE.search(name) for name in names)


USER_VISIBLE = re.compile(r'^(app|components|public|styles)/|\.css$|^tailwind\.config\.')
NOT_VISIBLE = re.compile(r'/generated/|__tests__/|\.(selftest|test|spec)\.[jt]sx?$')


def user_visible_files(repo, names):
    if not any(os.path.exists(os.path.join(repo, name)) for name in ('next.config.ts', 'next.config.js', 'next.config.mjs')):
        return []
    return [name for name in names if USER_VISIBLE.search(name) and not NOT_VISIBLE.search(name)]


def screenshot_issues(found, visible):
    if not visible:
        return []
    lines = section(found, 'staging verification') or []
    if re.search(r'!\[[^\]]*\]\(|<img\s|^https://github\.com/user-attachments/assets/\S+\s*$', '\n'.join(lines), re.I | re.M):
        return []
    return ['this frontend PR changes what users see (%s) but "## Staging verification" has no screenshot or video. Attach one'
            ' captioned image per changed screen, <head> metadata and link previews included: local production build'
            ' before the PR opens, stage after the deploy (pr-body skill)' % ', '.join(visible[:3])]


SPEC_FILE = re.compile(r'(^|/)specs/.*\.ya?ml$|openapi[^/]*\.ya?ml$')
REMOVED_SPEC_KEY = re.compile(r'^-\s*(-\s+\S|(?!(description|summary|title|version|examples?):)[\w$/{}.\'"-]+:(\s|$))')


def api_change_issues(repo, base, text, names):
    specs = [name for name in names if SPEC_FILE.search(name)]
    if not specs:
        return []
    block = re.search(r'^## API changes\s*$(.*?)(?=^## |\Z)', text, re.M | re.S | re.I)
    if block is None:
        return ['this PR changes the API spec (%s) but has no "## API changes" section showing each changed operation'
                ' as a request and response (pr-body skill, "Spec PRs")' % ', '.join(specs[:2])]
    exchange = block.group(1)
    issues = []
    if not re.search(r'^(GET|POST|PUT|PATCH|DELETE) /', exchange, re.M) or not re.search(r'^HTTP/\S+ \d{3}', exchange, re.M):
        issues.append('"## API changes" needs a fenced request (`GET /v1/...`) and response (`HTTP/1.1 200 OK`) with'
                      ' JSON for each added or changed operation (pr-body skill, "Spec PRs")')
    removed = git(repo, 'diff', '-U0', 'origin/%s...HEAD' % base, '--', *specs).split('\n')
    if any(REMOVED_SPEC_KEY.search(line) for line in removed if not line.startswith('---')):
        has_pair = re.search(r'^\W*before\b', exchange, re.M | re.I) and re.search(r'^\W*after\b', exchange, re.M | re.I)
        if not has_pair:
            issues.append('the spec diff removes or changes lines but "## API changes" has no Before and After block'
                          ' for them (pr-body skill, "Spec PRs")')
    return issues


def touches_database(repo, base, names):
    if any(re.search(r'(^|/)(flyway|migrations|db/migration)/.*\.sql$|Repository(Impl)?\.java$', name) for name in names):
        return True
    added = git(repo, 'diff', '-U0', 'origin/%s...HEAD' % base, '--', 'src/main/*.java', '*/src/main/*.java')
    return bool(re.search(r'^\+.*(DSLContext|\bdsl\.|\btx\.)', added, re.M))


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True).stdout


def check(repo, base, title, body_path):
    text = pr_text(title, body_path)
    issues = []
    if re.search(r'Generated with \[?Claude Code|🤖', text):
        issues.append('remove the "🤖 Generated with Claude Code" footer (CLAUDE.md: no footer in PR descriptions)')
    dashes = [line.strip()[:100] for line in text.split('\n') if '—' in line]
    if dashes:
        issues.append('em dashes in the PR title or description (no-em-dashes skill), for example: %s' % dashes[0])
    history = re.search(r'.{0,40}\b(supersedes|reversed from|corrects an earlier|earlier claim)\b.{0,40}', text, re.I)
    if history:
        issues.append('PR text states history, not the current design (CLAUDE.md, "Docs and PR text state the current design as fact"): "%s"' % history.group(0).strip())
    try:
        with open(os.path.join(repo, 'CLAUDE.md')) as rules_file:
            rules = rules_file.read()
    except OSError:
        rules = ''
    names = changed_files(repo, base)
    found = sections(text)
    issues += screenshot_issues(found, user_visible_files(repo, names))
    issues += api_change_issues(repo, base, text, names)
    if not changes_code(names):
        return issues
    database = touches_database(repo, base, names)
    if 'Requirements table' in rules:
        issues += requirements_issues(found, text)
    if 'Count the Queries in the PR' in rules and database and section(found, 'statements') is None:
        issues.append('the change touches the database but the description has no "## Statements" list (CLAUDE.md, "Count the Queries in the PR")')
    if 'Staging verification' in rules and section(found, 'staging verification') is None:
        issues.append('no "## Staging verification" section; before the deploy it says "Not deployed yet" (CLAUDE.md, Pull Requests and Deploys)')
    return issues


if __name__ == '__main__':
    print('\n'.join('- ' + issue for issue in check(*sys.argv[2:6])))
