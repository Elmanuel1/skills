#!/bin/bash
# Eval for scripts/mechanical-checks.sh. Free and offline: no model calls.
# Builds a throwaway repo with an origin, seeds one rule break per case on its own branch, runs the script checks,
# and expects each case to fail with its rule's message; the clean cases must pass.
# The throwaway repo gets sample-CLAUDE.md, which holds the phrases that switch the PR description checks on.
# Usage: bash <skills>/review/evals/run_script_checks_eval.sh

here=$(cd "$(dirname "$0")" && pwd)
checks="$here/../scripts/mechanical-checks.sh"
repo_rules="$here/sample-CLAUDE.md"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
pass=0
fail=0

git init -q --bare "$work/origin.git"
git clone -q "$work/origin.git" "$work/repo" 2>/dev/null
cd "$work/repo" || exit 2
git config user.email eval@example.com
git config user.name eval
src=libs/api/src/main/java/com/example/x
mkdir -p "$src" flyway
cp "$repo_rules" CLAUDE.md
printf 'package com.example.x;\n\npublic class Small {\n    int one() { return 1; }\n}\n' > "$src/Small.java"
{ printf 'package com.example.x;\n\npublic class Big {\n'; for i in $(seq 1 205); do printf '    int m%s() { return %s; }\n' "$i" "$i"; done; printf '}\n'; } > "$src/Big.java"
spec=specs/openapi.yaml
mkdir -p specs
printf 'paths:\n  /v1/orders:\n    get:\n      operationId: listOrders\n      parameters:\n        - name: status\n          in: query\n          schema:\n            type: string\n' > "$spec"
git add -A && git commit -qm base && git branch -M main && git push -q origin main

body="$work/body.md"
good_body="$work/good.md"
cat > "$good_body" <<'EOF'
## Summary
Adds a method.

## Reviews
- Requirements: none apply, an eval fixture.
- Script checks: clean. `/code-review`: no findings. Round 1: PASS.
- code-design: checked. Architecture: fits. Complexity: none. Duplication: none.
- Stage skills: test PASS. Security: no new input or connection.

## Staging verification
Not deployed yet.
EOF

# case <name> <expect: pass | text the output must contain> <base> <title> <body> ; the branch is already seeded
expect() {
  local name=$1 want=$2 base=$3 title=$4 bodyfile=$5 out status
  out=$(bash "$checks" "$base" "$title" "$bodyfile" 2>/dev/null)
  status=$?
  if [ "$want" = pass ]; then
    if [ $status -eq 0 ]; then pass=$((pass + 1)); echo "PASS $name"; else fail=$((fail + 1)); echo "FAIL $name: expected a clean run, got:"; echo "$out" | sed 's/^/    /'; fi
  elif [ $status -ne 0 ] && grep -qF -- "$want" <<<"$out"; then
    pass=$((pass + 1)); echo "PASS $name"
  else
    fail=$((fail + 1)); echo "FAIL $name: expected \"$want\", got (exit $status):"; echo "$out" | sed 's/^/    /'
  fi
}

branch() { git checkout -q main && git checkout -q -b "$1"; }
commit() { git add -A && git commit -qm "$1"; }

branch clean
printf 'package com.example.x;\n\npublic class Two {\n    int two() { return 2; }\n}\n' > "$src/Two.java"; commit clean
expect "clean code, no PR text" pass main
expect "clean code, good PR text" pass main "x: add Two" "$good_body"

branch else-branch
printf 'package com.example.x;\n\npublic class Branchy {\n    int f(boolean a) {\n        if (a) {\n            return 1;\n        } else {\n            return 2;\n        }\n    }\n}\n' > "$src/Branchy.java"; commit else
expect "else in production Java" "else is not allowed" main

branch subquery
mkdir -p flyway
printf 'DELETE FROM orders WHERE id IN (SELECT order_id FROM stale);\n' > flyway/V9__prune.sql; commit subquery
expect "subquery in a migration" "subqueries are not allowed" main

branch mixed
mkdir -p flyway
printf 'ALTER TABLE orders ADD COLUMN note TEXT;\n' > flyway/V10__note.sql
printf 'package com.example.x;\n\npublic class Note {}\n' > "$src/Note.java"; commit mixed
expect "migration and code in one PR" "changes a Flyway migration and other code" main

branch new-big
{ printf 'package com.example.x;\n\npublic class Huge {\n'; for i in $(seq 1 201); do printf '    int h%s() { return %s; }\n' "$i" "$i"; done; printf '}\n'; } > "$src/Huge.java"; commit huge
expect "new file over 200 lines" "new file" main

branch grew
sed -i.bak 's/^}$/    int extra() { return 0; }\n}/' "$src/Big.java" && rm "$src/Big.java.bak"; commit grew
expect "old file over 200 grew" "already over 200 and grew" main

branch predicate
printf 'package com.example.x;\n\npublic interface OrderService {\n    boolean isOpen(String id);\n}\n' > "$src/OrderService.java"; commit predicate
expect "isX on a service" "no isX/hasX/canX boolean methods on a service" main

branch dsl-pair
printf 'package com.example.x;\n\nimport org.jooq.DSLContext;\n\npublic interface OrderRepository {\n    String findById(String id);\n    String findById(DSLContext db, String id);\n}\n' > "$src/OrderRepository.java"; commit pair
expect "repository method with and without DSLContext" "exists with and without a DSLContext" main

branch base
expect "base is not main" "every PR targets main" feat/lower

branch dirty
printf 'package com.example.x;\n\npublic class Dirty {}\n' > "$src/Small.java"
expect "uncommitted changes" "uncommitted changes" main
git checkout -q -- "$src/Small.java"

branch pr-text
printf 'package com.example.x;\n\npublic class Three {}\n' > "$src/Three.java"; commit three
printf '## Summary\nAdds Three \xe2\x80\x94 a class.\n\n\xf0\x9f\xa4\x96 Generated with [Claude Code](https://claude.com/claude-code)\n' > "$body"
expect "PR text: footer" "Generated with Claude Code\" footer" main "x: add Three" "$body"
expect "PR text: em dash" "em dashes in the PR title or description" main "x: add Three" "$body"
expect "PR text: no review rounds" "no \"## Reviews\" section" main "x: add Three" "$body"
sed 's/Round 1: PASS.//' "$good_body" > "$body"
expect "PR text: Reviews without rounds" "does not state the result of: round" main "x: add Three" "$body"
table='| Round | Commit | Verdict | New findings | Still open |\n|---|---|---|---|---|\n| 1 | abc | FAIL | 1 | 0 |\n| 2 | def | PASS | 0 | 0 |\n'
sed "s/ Round 1: PASS.\$/\n\n$table/" "$good_body" > "$body"
expect "PR text: rounds in a table" pass main "x: add Three" "$body"
sed -i 's/| PASS | 0 | 0 |/| FAIL | 1 | 0 |/' "$body"
expect "PR text: a table with no passed round" "names no round that passed" main "x: add Three" "$body"

sed "s/ Round 1: PASS.\$/\n\n$table\n| Skill | Verdict | Why |\n|---|---|---|\n| test | PASS | I paid while a charge was pending. A job not run yet is skipped. |\n/" "$good_body" > "$body"
expect "PR text: the reviewer's own words can say pending" pass main "x: add Three" "$body"
sed "s/ Round 1: PASS.\$/\n\n$table\n| Skill | Verdict | Why |\n|---|---|---|\n| test | pending | |\n/" "$good_body" > "$body"
expect "PR text: a verdict that is pending" 'still says "pending"' main "x: add Three" "$body"
sed '/Requirements: none apply/d; s/^## Reviews/## Requirements\nNone apply: an eval fixture.\n\n&/' "$good_body" > "$body"
expect "PR text: the reason no requirement applies under its heading" pass main "x: add Three" "$body"

branch ignored-ref
mkdir -p .claude/skills/x/hidden
printf 'hidden/\n' > .gitignore
printf '# X\n\nSee [the guide](hidden/guide.md).\n' > .claude/skills/x/SKILL.md
printf 'guide\n' > .claude/skills/x/hidden/guide.md
commit ignored
expect "doc links a gitignored file" "refers to but git does not track" main

branch global-ref
mkdir -p .claude/skills/y
printf '# Y\n\nSee `~/.claude/skills/design/references/plan-audit.md`.\n' > .claude/skills/y/SKILL.md
commit global
expect "doc names a file in the global skills folder" pass main

branch spaced-body
printf 'package com.example.x;\n\npublic class Four {}\n' > "$src/Four.java"; commit four
mkdir -p "$work/with space"
printf '## Summary\nAdds Four.\n\n\xf0\x9f\xa4\x96 Generated with [Claude Code](https://claude.com/claude-code)\n' > "$work/with space/body.md"
expect "PR text: body path with a space" "Generated with Claude Code\" footer" main "x: add Four" "$work/with space/body.md"

branch frontend-metadata
printf 'export default {};\n' > next.config.ts
mkdir -p app && printf 'png' > app/opengraph-image.png; commit frontend
expect "frontend PR: metadata image, no screenshot" "has no screenshot" main "x: new link preview" "$good_body"
sed 's/^Not deployed yet.$/![Link preview with the new banner](.\/preview.png)/' "$good_body" > "$body"
expect "frontend PR: metadata image with screenshot" pass main "x: new link preview" "$body"
sed 's/^Not deployed yet.$/Deployed to stage.\n\n### 1. Link preview banner: PASS\n![Link preview with the new banner](.\/preview.png)\n\n### Regression\n![Order list](.\/orders.png)/' "$good_body" > "$body"
expect "frontend PR: screenshots under ### subheadings" pass main "x: new link preview" "$body"
sed 's/^Not deployed yet.$/### OU-01: The banner shows\nThe link is shared and the banner appears.\n\nhttps:\/\/github.com\/user-attachments\/assets\/00000000-0000/' "$good_body" > "$body"
expect "frontend PR: a journey's video counts as its proof" pass main "x: new link preview" "$body"
sed 's/^Not deployed yet.$/Deployed to stage.\n\n### 1. Link preview banner: PASS\nShown on stage./' "$good_body" > "$body"
expect "frontend PR: ### subheadings with no screenshot" "has no screenshot" main "x: new link preview" "$body"

branch frontend-selftest
printf 'export default {};\n' > next.config.ts
mkdir -p app && printf 'export {};\n' > app/x.selftest.ts; commit selftest
expect "frontend PR: selftest only needs no screenshot" pass main "x: add a selftest" "$good_body"

exchange='```http
GET /v1/orders?status=unpaid&status=paid
```

```http
HTTP/1.1 200 OK

{ "data": [], "pagination": { "cursor": null } }
```'
spec_body() { { sed '/^## Reviews$/,$d' "$good_body"; printf '## API changes\n%s\n%s\n\n' "$1" "$exchange"; sed -n '/^## Reviews$/,$p' "$good_body"; } > "$body"; }

branch spec-added
printf '        - name: dueThisWeek\n          in: query\n          schema:\n            type: boolean\n' >> "$spec"; commit added
expect "spec PR: no API changes section" "has no \"## API changes\" section" main "spec: add dueThisWeek" "$good_body"
{ sed '/^## Reviews$/,$d' "$good_body"; printf '## API changes\nAdds `dueThisWeek`.\n\n'; sed -n '/^## Reviews$/,$p' "$good_body"; } > "$body"
expect "spec PR: prose only, no exchange" "needs a fenced request" main "spec: add dueThisWeek" "$body"
spec_body ''
expect "spec PR: addition with an exchange" pass main "spec: add dueThisWeek" "$body"

branch spec-changed
sed -i.bak 's/            type: string/            type: array/' "$spec" && rm "$spec.bak"; commit changed
spec_body ''
expect "spec PR: change with no Before and After" "no Before and After block" main "spec: status takes several values" "$body"
spec_body $'**Before**\n\n```http\nGET /v1/orders?status=unpaid\n```\n\n**After**\n'
expect "spec PR: change with Before and After" pass main "spec: status takes several values" "$body"

branch body-rules
printf 'package com.example.x;\n\npublic class Six {\n    int six() { return 6; }\n}\n' > "$src/Six.java"; commit six
sed 's/ `\/code-review`: no findings.//' "$good_body" > "$body"
expect "PR text: Reviews without /code-review" "does not state the result of: /code-review" main "x: add Six" "$body"
sed -e 's/ Duplication: none.//' -e 's/ Security: no new input or connection.//' "$good_body" > "$body"
expect "PR text: Reviews without duplication and security" "does not state the result of: duplication, security" main "x: add Six" "$body"
sed 's/Round 1: PASS./Round 1: FAIL, 2 findings./' "$good_body" > "$body"
expect "PR text: no round passed" "names no round that passed" main "x: add Six" "$body"
sed 's/Complexity: none./Complexity: pending./' "$good_body" > "$body"
expect "PR text: Reviews placeholder" "still says \"pending\"" main "x: add Six" "$body"
requirements() { { sed '/^- Requirements:/d' "$good_body"; printf '\n## Requirements\n| ID | Status | Met at | Proved by |\n|---|---|---|---|\n| X-1 | %s | `Six.six` | %s |\n' "$1" "$2"; } > "$body"; }
requirements 'PASS (mostly)' '`SixSpec`'
expect "PR text: Requirements status not exact" "status must be exactly one of" main "x: add Six" "$body"
requirements 'Pending: it must pass on stage' '`SixSpec`'
expect "PR text: a requirement that waits for its stage test" pass main "x: add Six" "$body"
requirements '**Pending:** search on stage' '`SixSpec`'
expect "PR text: a pending requirement in bold" pass main "x: add Six" "$body"
requirements 'Pending, PASS locally' '`SixSpec`'
expect "PR text: a pending requirement that says only that it passed locally" "status must be exactly one of" main "x: add Six" "$body"
requirements 'Pending' '`SixSpec`'
expect "PR text: a pending requirement that does not say what is left" "status must be exactly one of" main "x: add Six" "$body"
requirements '**PASS**' '`SixSpec` "returns six"'
expect "PR text: PASS row names a test the branch lacks" "names a test the branch does not have: SixSpec" main "x: add Six" "$body"
mkdir -p libs/api/src/test/groovy/com/example/x
printf 'class SixSpec extends spock.lang.Specification {}\n' > libs/api/src/test/groovy/com/example/x/SixSpec.groovy; commit spec
expect "PR text: PASS row names a test the branch has" pass main "x: add Six" "$body"
deployed=$(git rev-parse HEAD)
sed "s/^Not deployed yet.\$/Verified on stage at $deployed./" "$good_body" > "$body"
expect "PR text: staging verified at HEAD" pass main "x: add Six" "$body"
printf '# Six\n' > SIX.md; commit docs
expect "PR text: only docs changed since staging" pass main "x: add Six" "$body"
printf 'package com.example.x;\n\npublic class Six {\n    int six() { return 66; }\n}\n' > "$src/Six.java"; commit six-again
expect "PR text: code changed since staging" "\"## Staging verification\" was recorded at" main "x: add Six" "$body"
sed "s/^Not deployed yet.\$/FAIL: tested on stage at $deployed, six() returns 6, expected 66./" "$good_body" > "$body"
expect "PR text: code changed since a staging run that recorded failures" pass main "x: add Six" "$body"
staging() { awk -v first="$1" -v second="$2" '$0 == "Not deployed yet." { print first; print second; next } { print }' "$good_body" > "$body"; }
staging "Tested on stage at $deployed." "| S-1 | six() | 66 | 6 | **FAIL** |"
expect "PR text: code changed since a staging run with a FAIL row" pass main "x: add Six" "$body"
staging "Tested on stage at $deployed." "| S-1 | six() | 66 | 6 | FAIL |  |"
expect "PR text: a FAIL row before the Approved by human column is a record" pass main "x: add Six" "$body"
staging "Verified on stage at $deployed." "Results are PASS / FAIL; S-1: PASS."
expect "PR text: a PASS / FAIL legend still counts as stale" "\"## Staging verification\" was recorded at" main "x: add Six" "$body"
staging "12 PASS, 0 FAIL on stage at $deployed." "| S-1 | six() | 6 | 6 | PASS |"
expect "PR text: a passing count line still counts as stale" "\"## Staging verification\" was recorded at" main "x: add Six" "$body"
staging "Retest pending: six() changed after the stage run at $deployed." "| S-1 | six() | 6 | 6 | PASS |"
expect "PR text: a retest-pending record waits for the next deploy" pass main "x: add Six" "$body"
staging "Tested on stage at $deployed." "| 1. Six | six() | 66 | 6 | REQUEST_CHANGES |"
expect "PR text: a stage REQUEST_CHANGES row is a record" pass main "x: add Six" "$body"
staging "REQUEST_CHANGES: 1. Six" "Tested on stage at $deployed."
expect "PR text: a stage REQUEST_CHANGES top line is a record" pass main "x: add Six" "$body"
staging "Waiting on the user: S-2 emails a supplier outside the team." "Verified on stage at $deployed."
expect "PR text: a case waiting on the user is a record" pass main "x: add Six" "$body"

code_case() { # code_case <name> <text the output must contain> <path> <content>
  branch "code-$1"
  mkdir -p "$(dirname "$3")"
  printf '%s\n' "$4" > "$3"; commit "$1"
  expect "code: $1" "$2" main
}
code_case properties-default "no default in a properties class" "$src/OrderProperties.java" 'package com.example.x;

public class OrderProperties {
    private int limit = 5;
}'
code_case repository-name "is named <Entity>Repository or <Entity>RepositoryImpl" "$src/repository/OrderStore.java" 'package com.example.x.repository;

class OrderStore {}'
code_case optional-param "Optional is never a parameter" "$src/Seven.java" 'package com.example.x;

import java.util.Optional;

class Seven {
    int seven(Optional<String> name) { return 7; }
}'
code_case suppress "fix the warning instead of suppressing it" "$src/Eight.java" 'package com.example.x;

@SuppressWarnings("unchecked")
class Eight {}'
code_case exception-handler "reuse the existing exception handler" "$src/OrderErrors.java" 'package com.example.x;

@org.springframework.web.bind.annotation.RestControllerAdvice
class OrderErrors {}'
code_case single-use-private "private method helper has one caller" "$src/Nine.java" 'package com.example.x;

class Nine {
    int nine() { return helper(); }

    private int helper() { return 9; }
}'
code_case unused-public "nothing in production code calls ten" "$src/Ten.java" 'package com.example.x;

public class Ten {
    public int ten() { return 10; }
}'
code_case em-dash "em dash in an added line" "$src/Eleven.java" "package com.example.x;

// Eleven $(printf '\xe2\x80\x94') a class.
class Eleven {}"
code_case spock-wildcard "verify mock calls with the exact arguments" libs/api/src/test/groovy/com/example/x/TwelveSpec.groovy 'class TwelveSpec extends spock.lang.Specification {
    def "saves"() {
        when: service.save("o-1")
        then: 1 * repository.save(_)
    }
}'
controller='package com.example.x;

import org.springframework.http.ResponseEntity;

class OrderController {
    @Override
    public ResponseEntity<String> getOrder(String id) { return ResponseEntity.ok(id); }
}'
code_case controller-untested "no test that names it has a 404 or 400 case" "$src/OrderController.java" "$controller"
mkdir -p libs/api/src/test/groovy/com/example/x
printf 'class OrderControllerSpec extends spock.lang.Specification {\n    def "unknown order is 404"() { expect: new OrderController() != null }\n    def "bad id is 400"() { expect: true }\n}\n' > libs/api/src/test/groovy/com/example/x/OrderControllerSpec.groovy; commit controller-spec
expect "code: controller with its 404 and 400 cases" pass main

branch root-module
mkdir -p src/main/java/com/example/x
printf 'package com.example.x;\n\npublic class Root {\n    int f(boolean a) {\n        if (a) {\n            return 1;\n        } else {\n            return 2;\n        }\n    }\n}\n' > src/main/java/com/example/x/Root.java; commit root
expect "a repo with src/main at its root" "else is not allowed" main

branch spring-migration
mkdir -p src/main/resources/db/migration
printf 'DELETE FROM orders WHERE id IN (SELECT order_id FROM stale);\n' > src/main/resources/db/migration/V9__prune.sql; commit spring-migration
expect "subquery in a db/migration folder" "subqueries are not allowed" main

branch no-rules
git rm -q CLAUDE.md
printf 'package com.example.x;\n\npublic class Thirteen {}\n' > "$src/Thirteen.java"; commit no-rules
printf '## Summary\nAdds Thirteen.\n' > "$body"
expect "a repo without the CLAUDE.md phrases needs no sections" pass main "x: add Thirteen" "$body"

git update-ref -d refs/remotes/origin/main
git remote set-url origin "$work/missing.git"
expect "no origin branch to compare with" "origin/main does not exist" main

echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
