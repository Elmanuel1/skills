# Skills

Skills for AI coding agents, in the [Agent Skills](https://agentskills.io) format. Each folder is one skill.

## Start here

1. Install the skills you want with the [skills CLI](https://github.com/vercel-labs/skills): `npx skills add Elmanuel1/skills`. Or copy the folders into `~/.claude/skills`.
2. Ask your agent to use the `sdlc` skill for a change. It runs design, build, test, review and release in order, and loads the other skills as it needs them.
3. Write your own stage test skill. [What it must do](sdlc/references/stage-testing.md) says what the other skills expect from it.
4. To make GitHub fail a pull request that skipped a step, follow [`ci-checks`](ci-checks/SKILL.md).

## Make them yours

The `build`, `test` and `review` skills hold house rules for a Java and Spring Boot backend with jOOQ and Flyway, Cloudflare Workers and Terraform. The examples use an invented online shop. Change the rules in `review/references/rules.md` to match your team.

Text adapted from other projects names its source at the end of the file, and its licence is linked there or in the skill's `licenses` folder.
