# Sample rules

The script checks eval copies this file into its throwaway repo as `CLAUDE.md`. Each phrase in the table switches one
check of the PR description on.

## Pull Requests and Deploys

| Phrase | What the description needs |
|---|---|
| Before a PR is ready, run the `review` skill | a `## Reviews` section with each check's result and a round that passed |
| The PR carries a Requirements table | a `## Requirements` table, and a real test for each PASS row |
| Count the Queries in the PR | a `## Statements` list when the change touches the database |
| Staging verification | a `## Staging verification` section, recorded after the last code change |
