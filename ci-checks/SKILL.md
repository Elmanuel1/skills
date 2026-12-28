---
name: ci-checks
description: Set up and change the two GitHub pull request checks behind the sdlc skills. ai-checks fails a pull request whose description lacks a pass for a skill, a review check, a requirement or its proof, and publishes a status page to the Artifacts tab. stack-check fails a stack of more than three open pull requests. Use when adding these checks to a repository, sharing them between repositories, adding or changing a rule in rules.toml, or changing the checks themselves.
compatibility: GitHub Actions with Python 3.11 or later, and the gh and jq commands on the runner.
---

# CI checks

| Check | What it does |
|---|---|
| `ai-checks` | Fails when a pull request's description lacks a pass for each skill and each review check its change needs. It runs no AI: it reads the verdicts the reviewer gave. |
| `stack-check` | Fails a pull request that makes a stack of more than three open pull requests. |

The code lives once, in an actions repo that your other repositories call. An actions repo is a repository that holds
GitHub actions: steps that a workflow in another repository can call. Each calling repository keeps only its own rules.

`<skill>` is the folder that holds this file. The `pr-body` skill writes the description these checks read, and the `review` skill gives the verdicts.

## Set up the actions repo

Run this in a new, empty repository's checkout:

```bash
cp -r <skill>/scripts/ai-checks <skill>/scripts/stack-check <skill>/scripts/versions .
mkdir -p .github/workflows scripts/ai-checks
cp <skill>/assets/actions-repo/workflows/*.yml .github/workflows/
cp <skill>/assets/actions-repo/rules/* scripts/ai-checks/
cp <skill>/assets/actions-repo/gitignore .gitignore
```

The workflows run on `ubuntu-latest`, so they work in any repository. If your CI uses other runners, change `runs-on` in each.

In `scripts/ai-checks/rules.toml` and `scripts/ai-checks/test_rules.py`, replace `your-org`, `your-app`, `your-web-app` and `your-actions` with your own names.

Two settings make it work, and each is set once:

- A private actions repo must let your other repositories use it: its Settings, Actions, General, Access.
- Dependabot, GitHub's update bot, must be able to read it: the organization's Dependabot settings.

Every merge to `main` gets the next number on its own, such as `v1.0.1`. Nobody adds a version by hand.

## Set up each repository that calls it

```bash
mkdir -p .github/workflows scripts/ai-checks
cp <skill>/assets/caller/workflows/*.yml .github/workflows/
cp <skill>/assets/caller/rules/* scripts/ai-checks/
```

1. In both workflows, replace `your-org/your-actions` with your actions repo, and `<full commit hash>` with the hash of a version's commit. Pin the hash, not the tag, because a tag can be moved.
2. Change `rules.toml` to match your folders. The one here is for a Java backend with Flyway migrations, Workers and Terraform. Its paths, such as `libs/api/openapi.yaml`, are examples.
3. `stage-testing` stands for your repository's own skill that tests a change on stage; the `sdlc` skill's `references/stage-testing.md` says what it must do. Rename it in `rules.toml` and the tests, or remove its rule and its place in `required`.
4. Change the tests beside `rules.toml` with it. `test_triggers.py` fails when a trigger has no example.
5. Have Dependabot watch `github-actions`: copy `assets/caller/dependabot.yml` to `.github/dependabot.yml`, or add its entry to yours. It opens a pull request when the actions repo has a newer version that is at least 3 days old.
6. Make both checks required on `main`, in the repository's branch rules.

With one repository, skip the actions repo. Copy `scripts/ai-checks` and `scripts/stack-check` to `.github/actions/`, call them as
`./.github/actions/ai-checks` and `./.github/actions/stack-check`, and add the check out step to the stack check's workflow.

## Add a rule

Each `[[rule]]` in `rules.toml` is one trigger: which change calls for which skill. The fields are described on `Rule` in [rules.py](scripts/ai-checks/rules.py).
A skill missed on a pull request is a rule to add here.

```toml
[[rule]]
skill = "customer-docs"
why = "an email users read"
path = 'resources/templates/.*\.html$'
```

If your skills come from a plugin, its name can stand before a skill's name in a description, such as `sdlc:review`. Put your plugin's name in place of `sdlc:` in
[ai_checks.py](scripts/ai-checks/ai_checks.py) and [reviews.py](scripts/ai-checks/reviews.py), and in their tests.

## Change an action

Test the change in another repository before it is reviewed. `ai-checks` fails the pull request in the actions repo, a draft too, until that run is recorded.

1. Push your branch to the actions repo.
2. In a repository that calls it, use one of your open pull requests or open a draft with a small test change, titled `trial: ...`. A link to any repository that `rules.toml` does not name does not count. Call the action there at your commit's full hash.
3. Check that it passes what it should pass and fails what it should fail.
4. Record it under `## Staging verification`: the link to that pull request, the hash it ran, and the API call that shows each result.
5. When the action changes again, run it again. Afterwards, put the old version back on your open pull request, or close the test one once this one merges.

## Run the tests

In the actions repo:

```bash
cp ai-checks/*.py ai-checks/page.html scripts/ai-checks/
python3 -m unittest discover -s scripts/ai-checks
python3 -m unittest discover -s stack-check
python3 -m unittest discover -s versions
```

In a calling repository, copy the same `ai-checks` files beside its `rules.toml` first. Do not commit the copies.
