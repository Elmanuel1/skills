"""What the PR description's Reviews, Requirements and Staging verification sections must say.

  pr_body_rules.py <repo> <base> <body-file>   prints one line per rule the description breaks
"""
import itertools
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pr_text_check import (cells, changed_files, column, git, own_lines, passed, requirement_rows, section,  # noqa: E402
                           sections, touches_database)

PLACEHOLDER = re.compile(r'\b(pending|tbd|todo|placeholder|to be added)\b', re.I)
NOT_RUN = re.compile(r'\bnot (run|done)( yet)?\b', re.I)
PROSE = re.compile(r'why|finding', re.I)
PASSED_ROUND = re.compile(r'round \d+\s*:\s*pass|verdict:\s*pass|^\|\s*\d+\s*\|[^|]*\|\s*(✅\s*)?pass\s*\|', re.I | re.M)
TEST_NAME = re.compile(r'`([A-Z][a-z]\w*(?:Spec|Test|Tests|IT))\b')
SHA = re.compile(r'\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b')
DOC = re.compile(r'\.md$|^\.specs/|^docs/')
RECORD = re.compile(r'(FAIL|REQUEST_CHANGES|Waiting on the user|Retest pending):')
FAIL_ROW = re.compile(r'^\|.*\|\s*[*`]*(FAIL|REQUEST_CHANGES)[*`]*\s*\|(?:\s*(?:true|false)?\s*\|)?$')
CODE_FILE = re.compile(r'\.(java|groovy|kt|ts|tsx|js|jsx|rs|py|sql)$')
SECURITY_FILE = re.compile(r'\.(java|groovy|kt|ts|tsx|js|jsx|rs|py|sql|tf|ya?ml|json|toml|properties|gradle)$|Dockerfile|^\.github/')
def app_code(names, database=False):
    return any(re.search(r'(^|/)src/main/', name) for name in names)


CHECKS = [  # name, how Reviews names its result, when it applies: the review skill's checks.md
    ('/code-review', r'/code-review', app_code),
    ('round', r'\bround\b', app_code),
    ('code-design', r'code[- ]design', lambda names, db: any(CODE_FILE.search(name) for name in names)),
    ('sql-transactions', r'sql[- ]transactions', lambda names, db: db),
    ('architecture', r'architecture', lambda names, db: True),
    ('complexity', r'complexity', lambda names, db: True),
    ('duplication', r'duplicat', lambda names, db: any(CODE_FILE.search(name) for name in names)),
    ('stage skills', r'stage[- ]skills?', lambda names, db: True),
    ('security', r'security', lambda names, db: any(SECURITY_FILE.search(name) for name in names)),
]


def reviews_issues(found, names, database):
    lines = section(found, 'review')
    if lines is None:
        return ['no "## Reviews" section with the review rounds and the result of each check (CLAUDE.md, "Before a PR is ready, run the `review` skill")']
    body = '\n'.join(own_lines(lines))
    code = app_code(names)
    absent = [name for name, label, applies in CHECKS if applies(names, database) and not re.search(label, body, re.I)]
    issues = ['"## Reviews" does not state the result of: %s' % ', '.join(absent)] if absent else []
    if code and 'round' not in absent and not PASSED_ROUND.search(body):
        issues.append('"## Reviews" names no round that passed (a PASS row in the table of rounds); the PR opens after a round passes (review skill)')
    # Leave out what the reviewer wrote in plain words, which can say "pending" about anything.
    kept, header = [], []
    for line in own_lines(lines):
        row = cells(line) if line.strip().startswith('|') else []
        header = (header or row) if row else []
        kept.append(' | '.join(cell for name, cell in itertools.zip_longest(header, row, fillvalue='') if not PROSE.fullmatch(name)) if row else line)
    said = '\n'.join(kept)
    placeholder = PLACEHOLDER.search(said) or (code and NOT_RUN.search(said))
    if placeholder:
        issues.append('"## Reviews" still says "%s": state each check\'s result (review skill)' % placeholder.group(0))
    return issues


def requirement_test_issues(repo, found):
    lines = section(found, 'requirements')
    header, rows = requirement_rows(own_lines(lines or []))
    if header is None or column(header, r'status|result') is None or column(header, r'prov|test') is None:
        return []
    status_col, test_col = column(header, r'status|result'), column(header, r'prov|test')
    tracked = {os.path.splitext(os.path.basename(name))[0] for name in git(repo, 'ls-files').split('\n')}
    issues = []
    for row in rows:
        if len(row) <= max(status_col, test_col) or not passed(row[status_col]):
            continue
        missing = [name for name in TEST_NAME.findall(row[test_col]) if name not in tracked]
        if missing:
            issues.append('Requirements row %s is PASS but names a test the branch does not have: %s' % (row[0], ', '.join(missing)))
    return issues


def staging_issues(repo, found, names):
    text = '\n'.join(section(found, 'staging verification') or [])
    # A section that records a failure, a case waiting on the user or a pending retest is a record, not a claim
    # that HEAD works.
    # Only the top line's marker and the Result column count, so a "PASS / FAIL" legend elsewhere does not.
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if lines and (RECORD.match(lines[0]) or any(FAIL_ROW.match(line) for line in lines)):
        return []
    stale = None
    for sha in SHA.findall(text):
        if not git(repo, 'rev-parse', '--verify', '--quiet', sha + '^{commit}').strip():
            continue
        since = git(repo, 'merge-base', sha, 'HEAD').strip()
        changed = [name for name in git(repo, 'diff', '--name-only', since, 'HEAD').split('\n')
                   if name and name in names and not DOC.search(name)]
        if not changed:
            return []
        stale = stale or (sha, changed)
    if stale is None:
        return []
    return ['"## Staging verification" was recorded at %s, but %s changed since; start it with "Retest pending:"'
            ' and follow Order in the sdlc skill\'s references/stage-testing.md' % (stale[0], ', '.join(stale[1][:3]))]


def check(repo, base, body_path):
    with open(os.path.expanduser(body_path)) as body_file:
        found = sections(body_file.read())
    try:
        with open(os.path.join(repo, 'CLAUDE.md')) as rules_file:
            rules = rules_file.read()
    except OSError:
        rules = ''
    names = changed_files(repo, base)
    database = touches_database(repo, base, names)
    issues = reviews_issues(found, names, database) if 'run the `review` skill' in rules else []
    if 'Requirements table' in rules:
        issues += requirement_test_issues(repo, found)
    if 'Staging verification' in rules:
        issues += staging_issues(repo, found, set(names))
    return issues


if __name__ == '__main__':
    found_issues = check(*sys.argv[1:4])
    if found_issues:
        print('\n'.join('- ' + issue for issue in found_issues))
