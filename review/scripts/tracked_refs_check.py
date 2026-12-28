"""Lists files that a changed .claude Markdown file refers to but git does not track.

A .gitignore rule can hide a skill file from the commit while the working tree still has it, so nothing fails
locally. This checks every relative Markdown link and every `.claude/skills/...` path in the changed docs.

  tracked_refs_check.py <repo> <base>   prints one "- <doc>: <path>" line per untracked reference
"""
import os
import re
import subprocess
import sys

LINK = re.compile(r'\]\(([^)#\s]+)(?:#[^)]*)?\)')
# A repo path only: `~/.claude/skills/...` is the user's global folder, not this repo.
SKILL_PATH = re.compile(r'(?<![~/\w])(\.claude/skills/[A-Za-z0-9_./-]+\.(?:md|sh|py|json))')


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True).stdout


def main(repo, base):
    tracked = set(git(repo, 'ls-files').split('\n'))
    changed = [f for f in git(repo, 'diff', '--name-only', '--diff-filter=AMR', 'origin/%s...HEAD' % base).split('\n')
               if f.startswith('.claude/') and f.endswith('.md')]
    for doc in changed:
        text = git(repo, 'show', 'HEAD:%s' % doc)
        refs = set()
        for target in LINK.findall(text):
            if re.match(r'^[a-z]+:', target) or target.startswith(('/', '~')):
                continue
            if '/' not in target and '.' not in target.strip('.'):
                continue
            refs.add(os.path.normpath(os.path.join(os.path.dirname(doc), target)))
        refs.update(SKILL_PATH.findall(text))
        for ref in sorted(refs):
            if ref in tracked or any(t.startswith(ref.rstrip('/') + '/') for t in tracked):
                continue
            if os.path.exists(os.path.join(repo, ref)) or ref.startswith('.claude/skills/'):
                print('- %s: %s' % (doc, ref))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
