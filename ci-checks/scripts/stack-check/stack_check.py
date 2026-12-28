#!/usr/bin/env python3
"""Fails when a pull request is stacked on so many open pull requests that the stack is over the limit.

Usage: stack_check.py <owner/repo> <pull request number>   (reads GitHub through the gh command)
A pull request is stacked on another open one when it targets that one's branch, or when it carries that one's commits.
The second case finds stacks in which every pull request targets main. A commit belongs to the lowest pull
request that carries it, so two pull requests side by side on a third are not stacked on each other.
"""
import functools
import json
import subprocess
import sys

LIMIT = 3


def pages(path):
    """Every item of a GitHub list. Only stdout is captured, so gh's own error reaches the job log."""
    found = subprocess.run(["gh", "api", "--paginate", "--slurp", f"{path}per_page=100"], check=True, stdout=subprocess.PIPE)
    return [item for page in json.loads(found.stdout) for item in page]


def owner(sha, carried):
    """The lowest of the pull requests that carry a commit: one that carries all of another's commits is above that one.
    When each has commits of its own, such as a lower one with a newer commit, it is the oldest."""
    carriers = {number: shas for number, shas in carried.items() if sha in shas}
    return min(number for number, shas in carriers.items() if not any(other < shas for other in carriers.values()))


def stack(number, open_pulls, commits_of, pulls_with):
    """The pull request and every open one it is stacked on, lowest number first."""
    by_number = {pull["number"]: pull for pull in open_pulls}
    found, queue = set(), [number]
    while queue:
        current = queue.pop()
        if current in found or current not in by_number:
            continue
        found.add(current)
        base = by_number[current]["base"]
        # Nothing is stacked on the default branch, even when a pull request is opened from it.
        below = base["label"] if base["ref"] != base["repo"]["default_branch"] else None
        queue += [pull["number"] for pull in open_pulls if pull["head"]["label"] == below]
        for sha in commits_of(current):
            # GitHub also lists a pull request whose branch has the commit from below its base, and the closed ones.
            carriers = pulls_with(sha)
            # What is already on the default branch stacks nothing, even after a squash leaves the commit in the branches above.
            if any(pull.get("merged_at") and pull["base"]["ref"] == pull["base"]["repo"]["default_branch"] for pull in carriers):
                continue
            others = {pull["number"] for pull in carriers} & set(by_number)
            queue.append(owner(sha, {pull: commits_of(pull) for pull in others | {current}}))
    return sorted(found)


def main(repo, number):
    @functools.cache
    def commits_of(pull):
        return {commit["sha"] for commit in pages(f"repos/{repo}/pulls/{pull}/commits?")}

    open_pulls = pages(f"repos/{repo}/pulls?state=open&")
    numbers = stack(int(number), open_pulls, commits_of, lambda sha: pages(f"repos/{repo}/commits/{sha}/pulls?"))
    names = ", ".join(f"#{found}" for found in numbers)
    if len(numbers) > LIMIT:
        print(f"::error title=Stack check::This stack has {len(numbers)} open pull requests ({names}); the limit is {LIMIT}. "
              "Merge or close a lower one, or fold this change into one of them.")
        return 1
    print(f"Stack of {len(numbers)}: {names}. The limit is {LIMIT}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
