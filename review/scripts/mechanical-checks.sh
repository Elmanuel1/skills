#!/bin/bash
# The review stage's script checks: the rules a script can see, run before any review round.
# Usage: mechanical-checks.sh [base] [pr-title] [pr-body-file]
# Prints one finding per line and exits 1 when any check fails; prints nothing and exits 0 when all pass.
# With a title and body file it also checks the PR text (footer, em dashes, history wording, required sections,
# screenshots on a frontend PR that changes what users see).

repo=$(git rev-parse --show-toplevel) || { echo "not inside a git repo"; exit 2; }
default_branch=$(git -C "$repo" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)
default_branch=${default_branch#origin/}
default_branch=${default_branch:-main}
base=${1:-$default_branch}
title=$2
body_file=$3
scripts_dir=$(cd "$(dirname "$0")" && pwd)
findings=""
add() { findings+="$1"$'\n'; }

command -v python3 >/dev/null || { echo "python3 is not installed, so the script checks can't run"; exit 2; }
if [ "$base" != "main" ] && [ "$base" != "$default_branch" ]; then
  echo "- every PR targets $default_branch; stack PRs with gh stack (gh stack link <lower> <upper>), never by pointing the base at another branch."
  exit 1
fi
git -C "$repo" fetch -q origin "$base" 2>/dev/null
git -C "$repo" rev-parse --verify -q "origin/$base^{commit}" >/dev/null || { echo "origin/$base does not exist, so there is nothing to compare the branch with"; exit 2; }

changed=$(git -C "$repo" diff --name-only "origin/$base...HEAD")
if grep -qE '(^|/)(flyway|db/migration)/.*\.sql$' <<<"$changed" && grep -qvE '(^|/)(flyway|db/migration|[^/]*jooq-classes)/' <<<"$changed"; then
  add "- this branch changes a Flyway migration and other code against $base. A migration is its own PR (stack the code PR on it with gh stack)."
fi
[ -n "$(git -C "$repo" status --porcelain --untracked-files=no)" ] && add "- the working tree has uncommitted changes; commit them so the review sees exactly what the PR will contain."
untracked_refs=$(python3 -I "$scripts_dir/tracked_refs_check.py" "$repo" "$base")
[ -n "$untracked_refs" ] && add "Files a changed .claude doc refers to but git does not track (ignored or never added):"$'\n'"$untracked_refs"

# Production source files hold at most 200 lines, not counting package/import/use lines. A new file over the
# limit fails; an existing file already over it may not grow. Tests and generated code are exempt.
code_lines() {
  grep -v -E '^[[:space:]]*(import|package|use|from)[[:space:]]' | wc -l | tr -d ' '
}
oversize=""
while IFS= read -r file; do
  case "$file" in
    */test/*|*/tests/*|*/__tests__/*|*Spec.groovy|*Test.java|*Tests.java|*.test.ts|*.test.tsx|*.spec.ts|*.spec.tsx|*/generated/*|*/build/*) continue ;;
  esac
  after=$(git -C "$repo" show "HEAD:$file" 2>/dev/null | code_lines)
  [ "${after:-0}" -le 200 ] && continue
  before=$(git -C "$repo" show "origin/$base:$file" 2>/dev/null | code_lines)
  if [ -z "$(git -C "$repo" cat-file -t "origin/$base:$file" 2>/dev/null)" ]; then
    oversize+="- $file: new file, $after lines (limit 200)"$'\n'
  elif [ "$after" -gt "${before:-0}" ]; then
    # An approved exception: the PR raises this file's entry in config/file-size-baseline.txt to cover its new size.
    allowed=$(git -C "$repo" show "HEAD:config/file-size-baseline.txt" 2>/dev/null | awk -F'\t' -v f="$file" '$1 == f { print $2 }')
    allowed_before=$(git -C "$repo" show "origin/$base:config/file-size-baseline.txt" 2>/dev/null | awk -F'\t' -v f="$file" '$1 == f { print $2 }')
    if [ -n "$allowed" ] && [ "$allowed" -ge "$after" ] && [ "$allowed" -gt "${allowed_before:-0}" ]; then
      continue
    fi
    oversize+="- $file: already over 200 and grew, $before -> $after lines (it may not grow; split it in this PR, take the same number of lines out, or raise its config/file-size-baseline.txt entry in this PR as an approved exception)"$'\n'
  fi
done < <(git -C "$repo" diff --name-only --diff-filter=AM "origin/$base...HEAD" -- '*.java' '*.kt' '*.groovy' '*.ts' '*.tsx' '*.rs' '*.py')

# Code shape rules a script can see ("Code shape rules" and "No subqueries" in references/rules.md), on added lines of
# production Java and on migrations.
added_java=$(git -C "$repo" diff -U0 "origin/$base...HEAD" -- 'src/main/*.java' '*/src/main/*.java' | grep -E '^\+[^+]')
added_sql=$(git -C "$repo" diff -U0 "origin/$base...HEAD" -- 'flyway/*.sql' '*/flyway/*.sql' 'migrations/*.sql' '*/migrations/*.sql' 'db/migration/*.sql' '*/db/migration/*.sql' | grep -E '^\+[^+]')
shape=""
else_lines=$(grep -nE '(^|[^A-Za-z_])else([^A-Za-z_]|$)' <<<"$added_java" | grep -vE '^[^:]+:[+][[:space:]]*(//|[*])')
[ -n "$else_lines" ] && shape+="- else is not allowed; return early instead:"$'\n'"$(head -5 <<<"$else_lines")"$'\n'
subq_java=$(grep -nE '\.asTable\(|DSL\.(exists|notExists)\(|[^A-Za-z]exists\((dsl|tx|db|DSL)|\.in\((dsl|tx|db|DSL)\.select|\.notIn\((dsl|tx|db|DSL)\.select|\.field\((dsl|tx|db|DSL)\.select' <<<"$added_java")
subq_sql=$(grep -niE '(exists|in)[[:space:]]*\([[:space:]]*select|from[[:space:]]*\([[:space:]]*select|=[[:space:]]*\([[:space:]]*select' <<<"$added_sql")
[ -n "$subq_java$subq_sql" ] && shape+="- subqueries are not allowed (EXISTS/IN select, derived tables, asTable, scalar subselects); use a join, DISTINCT ON, UPDATE ... FROM or a second simple query:"$'\n'"$(head -5 <<<"$subq_java$subq_sql")"$'\n'
# A repository method may exist once: never one overload with a DSLContext and one without.
for iface in $(git -C "$repo" diff --name-only --diff-filter=AM "origin/$base...HEAD" -- 'src/main/*Repository.java' '*/src/main/*Repository.java'); do
  methods=$(git -C "$repo" show "HEAD:$iface" 2>/dev/null | grep -oE '^[[:space:]]+[][A-Za-z<>?, ]+[[:space:]]+[a-z][A-Za-z0-9]*\([^)]*' | sed -E 's/^[[:space:]]+//')
  for name in $(grep -oE '[a-z][A-Za-z0-9]*\(' <<<"$methods" | tr -d '(' | sort -u); do
    with_db=$(grep -cE "[[:space:]]$name\(DSLContext" <<<"$methods")
    without_db=$(grep -E "[[:space:]]$name\(" <<<"$methods" | grep -vcE "$name\(DSLContext")
    [ "$with_db" -gt 0 ] && [ "$without_db" -gt 0 ] && shape+="- $iface: $name exists with and without a DSLContext; keep one version (the DSLContext one) and change the callers"$'\n'
  done
done
# No boolean isX/hasX/canX on a service: a service returns data (a model), and the model answers the question.
service_preds=$(git -C "$repo" diff -U0 "origin/$base...HEAD" -- 'src/main/*Service.java' '*/src/main/*Service.java' 'src/main/*ServiceImpl.java' '*/src/main/*ServiceImpl.java' \
  | grep -E '^\+[[:space:]]+(public[[:space:]]+)?(default[[:space:]]+)?boolean[[:space:]]+(is|has|can)[A-Z][A-Za-z0-9]*\(')
[ -n "$service_preds" ] && shape+="- no isX/hasX/canX boolean methods on a service; return a model (or put the question on the entity's model) and ask it there:"$'\n'"$(head -5 <<<"$service_preds")"$'\n'
# Permissions are checked with @PreAuthorize on the controller, never by calling the evaluator in code.
perm_calls=$(grep -E '[A-Za-z_]\.hasPermission\(' <<<"$added_java" | grep -vE '@PreAuthorize')
[ -n "$perm_calls" ] && shape+="- permission checks in code are not allowed; use @PreAuthorize(\"hasPermission(#companyId, 'company', '…')\") on the controller method:"$'\n'"$(head -5 <<<"$perm_calls")"$'\n'
# No canX/isX ability flags in API responses: the client derives them from the caller's role and the resource state.
spec_flags=$(git -C "$repo" diff -U0 "origin/$base...HEAD" -- '*.yaml' '*.yml' | grep -E '^\+[[:space:]]+can[A-Z][A-Za-z0-9]*:[[:space:]]*$')
[ -n "$spec_flags" ] && shape+="- no canX properties in API responses; the client derives them from the role (the roles in the token, the permissions endpoint) and the resource's state:"$'\n'"$(head -5 <<<"$spec_flags")"$'\n'
# Javadoc a change adds must be standard Javadoc (code-design skill, "Javadoc: one short sentence, or none").
javadoc=$(git -C "$repo" diff -U0 "origin/$base...HEAD" -- 'src/main/*.java' '*/src/main/*.java' | python3 -I "$scripts_dir/javadoc_check.py")
[ -n "$javadoc" ] && shape+="- Javadoc added in this PR is not standard Javadoc (a third-person verb summary such as 'Returns …', one sentence, a period, {@code} not Markdown), or delete it when the name says it:"$'\n'"$(head -15 <<<"$javadoc")"$'\n'
# The repo's PMD rules (no else, no nested if, the CLAUDE.md text rules) run here, so a script finds them, not the review.
if [ -f "$repo/gradle/pmd-ratchet.gradle" ] && [ -x "$repo/gradlew" ] && git -C "$repo" diff --name-only "origin/$base...HEAD" -- 'src/main/*.java' '*/src/main/*.java' | grep -q .; then
  pmd_out=$(cd "$repo" && ./gradlew -q pmdRatchet 2>&1) || shape+="- ./gradlew pmdRatchet failed (the repo's PMD rules):"$'\n'"$(grep -vE '^\s*$|^\* (Try|Get more)|^> Run with|^BUILD FAILED' <<<"$pmd_out" | tail -30)"$'\n'
fi
# Test cost (test skill, references/test-cost.md): an added test line that starts its own Spring context, its own
# container or a real wait. Each must be counted, with its reason, under the PR's "## Test cost".
added_tests=$(git -C "$repo" diff -U0 "origin/$base...HEAD" -- 'src/test/*.groovy' '*/src/test/*.groovy' 'src/test/*.java' '*/src/test/*.java' \
  | awk '/^\+\+\+ b\//{f=substr($0,7); next} /^\+[^+]/{print f": "substr($0,2)}')
cost=$(grep -E '@(DynamicPropertySource|SpringBean|MockitoBean|MockitoSpyBean|MockBean|TestPropertySource|DirtiesContext)([^A-Za-z]|$)|new (PostgreSQL|Generic|LocalStack|Kafka|MySQL|Redis)Container|Thread\.sleep\(|new PollingConditions|[^A-Za-z_.]sleep\([0-9]' <<<"$added_tests")
if [ -n "$cost" ] && ! { [ -n "$body_file" ] && grep -q '^## Test cost' "$body_file"; }; then
  add "Test cost (each line below starts a Spring context, a container or a wait; extend the module's shared base, or count each with its reason under the PR's \"## Test cost\"):"$'\n'"$(head -10 <<<"$cost" | sed 's/^/- /')"
fi
code_rules=$(python3 -I "$scripts_dir/code_rules.py" "$repo" "$base")
[ -n "$code_rules" ] && add "Code rules (added lines and new files; code_rules.py):"$'\n'"$code_rules"
[ -n "$oversize" ] && add "File size (production files at most 200 lines, not counting package/import lines; an older file over it may not grow):"$'\n'"$oversize"
[ -n "$shape" ] && add "Code shape:"$'\n'"$shape"

if [ -n "$title" ] && [ -n "$body_file" ]; then
  pr_text_issues=$(python3 -I "$scripts_dir/pr_text_check.py" check "$repo" "$base" "$title" "$body_file"; python3 -I "$scripts_dir/pr_body_rules.py" "$repo" "$base" "$body_file")
  [ -n "$pr_text_issues" ] && add "PR title and description:"$'\n'"$pr_text_issues"
fi

[ -z "$findings" ] && exit 0
printf '%s' "$findings"
exit 1
