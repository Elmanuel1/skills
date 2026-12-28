"""Code rules a script can see on the lines and files a branch adds, from the user's own review comments.

  code_rules.py <repo> <base>   prints one finding per line
"""
import os
import re
import subprocess
import sys

MAIN_JAVA = re.compile(r'(^|/)src/main/.*\.java$')
PROPERTY_DEFAULT = re.compile(r'^\s*(private|protected|public)?\s*(?!static\b)(final\s+)?[\w<>\[\], ?.]+\s+\w+\s*=\s*[^=]')
OPTIONAL_PARAM = re.compile(r'^\s*(public|protected|private|static|final|default|\s)*[\w<>\[\], ?.]+\s+\w+\([^)]*\bOptional<')
PRIVATE_METHOD = re.compile(r'^\s*private\s+(static\s+)?(final\s+)?[\w<>\[\], ?.]+\s+(\w+)\(')
PUBLIC_METHOD = re.compile(r'^\s*public\s+(static\s+)?(final\s+)?[\w<>\[\], ?.]+\s+(\w+)\(')
WILDCARD_VERIFY = re.compile(r'^\s*(\w+:\s*)?([1-9]\d*|_|\(\d+\.\.\w*\))\s*\*\s*[\w.]+\.\w+\((.*[(,]\s*)?_\s*[,)]')
OPERATION = re.compile(r'^\s*public\s+ResponseEntity<')
EM_DASH = '—'


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True).stdout


def added_lines(repo, base):
    diff = git(repo, 'diff', '-U0', 'origin/%s...HEAD' % base)
    lines, current = {}, None
    for line in diff.split('\n'):
        if line.startswith('+++ '):
            current = line[6:] if line.startswith('+++ b/') else None
            continue
        if current and line.startswith('+') and not line.startswith('+++'):
            lines.setdefault(current, []).append(line[1:])
    return lines


def head_file(repo, name):
    return git(repo, 'show', 'HEAD:' + name)


def class_rules(added, new_files):
    findings = []
    for name in new_files:
        if not MAIN_JAVA.search(name) or name.endswith('package-info.java'):
            continue
        folder, base = os.path.basename(os.path.dirname(name)), os.path.basename(name)
        for package, suffix in (('repository', 'Repository'), ('service', 'Service')):
            if folder == package and not re.fullmatch(r'[A-Z]\w*%s(Impl)?\.java' % suffix, base):
                findings.append('%s: a class in a %s package is named <Entity>%s or <Entity>%sImpl' % (name, package, suffix, suffix))
    for name, lines in added.items():
        if not MAIN_JAVA.search(name):
            continue
        for line in lines:
            if name.endswith('Properties.java') and PROPERTY_DEFAULT.match(line):
                findings.append('%s: no default in a properties class; each environment sets the value: %s' % (name, line.strip()))
            if OPTIONAL_PARAM.match(line):
                findings.append('%s: Optional is never a parameter; take the value or null: %s' % (name, line.strip()))
            if '@SuppressWarnings' in line:
                findings.append('%s: fix the warning instead of suppressing it: %s' % (name, line.strip()))
            if re.search(r'@([\w.]*\.)?((Rest)?ControllerAdvice|ExceptionHandler)\b', line):
                findings.append('%s: reuse the existing exception handler for that status; add one only when none matches: %s' % (name, line.strip()))
    return findings


def method_rules(repo, added):
    findings = []
    for name, lines in added.items():
        if not MAIN_JAVA.search(name):
            continue
        text, stem = head_file(repo, name), re.sub(r'(Impl)?\.java$', '', os.path.basename(name))
        for line in lines:
            private = PRIVATE_METHOD.match(line)
            if private:
                uses = len(re.findall(r'(\b|::)%s\b' % re.escape(private.group(3)), text)) - 1
                if uses <= 1:
                    findings.append('%s: private method %s has %s; inline it or delete it' % (name, private.group(3), 'one caller' if uses else 'no caller'))
            public = PUBLIC_METHOD.match(line)
            if public and not annotated(text, line) and not unused_exempt(public.group(3)):
                callers = [ref for ref in git(repo, 'grep', '-lw', public.group(3), '--', 'src/main/*', '*/src/main/*').split('\n')
                           if ref and not os.path.basename(ref).startswith(stem)]
                if not callers and len(re.findall(r'\b%s\(' % re.escape(public.group(3)), text)) <= 1:
                    findings.append('%s: nothing in production code calls %s; delete it or say who will' % (name, public.group(3)))
    return findings


def annotated(text, line):
    lines = text.split('\n')
    index = next((i for i, candidate in enumerate(lines) if candidate == line), 0)
    above = [candidate.strip() for candidate in lines[max(0, index - 4):index] if candidate.strip()]
    return bool(above) and above[-1].startswith('@')


def unused_exempt(method):
    return method in ('main', 'equals', 'hashCode', 'toString') or method[:1].isupper()


def test_rules(repo, added):
    findings = []
    for name, lines in added.items():
        if name.endswith('Spec.groovy'):
            findings += ['%s: verify mock calls with the exact arguments, not `_`: %s' % (name, line.strip())
                         for line in lines if WILDCARD_VERIFY.match(line)]
        if not (MAIN_JAVA.search(name) and name.endswith('Controller.java')) or not any(OPERATION.match(line) for line in lines):
            continue
        controller = os.path.basename(name)[:-len('.java')]
        specs = [path for path in git(repo, 'grep', '-lw', controller, 'HEAD', '--', 'src/test/*', '*/src/test/*').split('\n') if path]
        text = '\n'.join(head_file(repo, path.split(':', 1)[-1]) for path in specs)
        absent = [code for code in ('404', '400') if code not in text]
        if absent:
            findings.append('%s adds an operation, but no test that names it has a %s case (test skill: every endpoint gets'
                            ' its 404, 403 and 400 cases)' % (name, ' or '.join(absent)))
    return findings


def em_dash_rules(added):
    findings = []
    for name, lines in added.items():
        dashed = next((text for text in lines if EM_DASH in text), None)
        if dashed is not None:
            findings.append('%s: em dash in an added line (no-em-dashes skill): %s' % (name, dashed.strip()[:100]))
    return findings


def check(repo, base):
    added = added_lines(repo, base)
    new_files = [name for name in git(repo, 'diff', '--name-only', '--diff-filter=A', 'origin/%s...HEAD' % base).split('\n') if name]
    return class_rules(added, new_files) + method_rules(repo, added) + test_rules(repo, added) + em_dash_rules(added)


if __name__ == '__main__':
    findings = check(*sys.argv[1:3])
    if findings:
        print('\n'.join('- ' + finding for finding in findings))
