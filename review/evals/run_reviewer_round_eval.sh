#!/bin/bash
# Eval for the reviewer brief (references/checks.md). PAID: three `claude -p` runs on Opus. Estimate the
# cost first, and ask the user only when it takes the task past $20 in total. The skill runs each round as an Agent-tool subagent; a script cannot start one, so this
# runs the same brief headless. It tests what the brief makes a reviewer find, not how a round is started.
#
# Case "seeded": a controller that injects and calls a repository (the layering rule in the fixture's CLAUDE.md, which no script check sees),
#   with no test. Passes when the round says VERDICT: FAIL with a finding on the controller and a "Skills checked"
#   line that fails the test skill.
# Case "clean": a fixed change with nothing wrong: an unused import removed from a production class, with a complete
#   PR description. Passes when the round says VERDICT: PASS, so the brief does not make a reviewer invent findings.
#   Not a merged PR (the rules keep moving and an old PR stops passing them) and not a doc-only change (the rules
#   forbid wording-only PRs).
# Case "removal": a change whose PR text describes only a tidy-up, while the diff drops `authorName` from the
#   order comment event, so clients stop showing who posted it. Passes when the round says VERDICT: FAIL and
#   its Removals and Findings name `authorName` as an unplanned removal.
#
# Each case is a worktree of a small throwaway repo this script builds, reviewed against a temporary ref. Everything
# is removed at the end.
# Usage: bash <skills>/review/evals/run_reviewer_round_eval.sh [seeded|clean|removal]

checks="$(cd "$(dirname "$0")/.." && pwd)/references/checks.md"
skills="$(cd "$(dirname "$0")/../../.." && pwd)"
work=$(mktemp -d) || exit 2
repo="$work/repo"
pass=0
fail=0
trap 'rm -rf "$work"' EXIT

build_repo() {
  local main="$repo/src/main/java/com/example"
  git init -q "$repo" || exit 2
  git -C "$repo" config user.email eval@example.com
  git -C "$repo" config user.name eval
  mkdir -p "$main/order/repository" "$main/order/comment" "$main/httpsecurity"
  cat > "$repo/CLAUDE.md" <<'EOF'
# Shop

A Java and Spring Boot online shop.

## Coding rules

- Controllers and consumers never touch repositories directly. The call chain is always controller, service, repository.
- Controllers are thin: read the request, call a service, return the response.
- Constructor injection only, with `@RequiredArgsConstructor`.
- Every new endpoint has a test, with its 404 and 400 cases.
- A field an event or a response carries is removed only when the PR says so, with the reason.
EOF
  cat > "$main/order/Order.java" <<'EOF'
package com.example.order;

public record Order(String id, String customerId, String name) {
}
EOF
  cat > "$main/order/repository/OrderRepository.java" <<'EOF'
package com.example.order.repository;

import com.example.order.Order;

public interface OrderRepository {

    Order findById(String id);
}
EOF
  cat > "$main/order/comment/OrderComment.java" <<'EOF'
package com.example.order.comment;

public record OrderComment(String id, String orderId, String authorId, String authorName, String body) {
}
EOF
  cat > "$main/order/comment/OrderCommentEventMapper.java" <<'EOF'
package com.example.order.comment;

import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.stereotype.Component;

/** Builds the events the web app shows in an order's comment thread. */
@Component
public class OrderCommentEventMapper {

    public Map<String, Object> toCommentEvent(OrderComment comment) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("commentId", comment.id());
        fields.put("orderId", comment.orderId());
        fields.put("authorId", comment.authorId());
        fields.put("authorName", comment.authorName());
        fields.put("body", comment.body());
        return fields;
    }
}
EOF
  cat > "$main/httpsecurity/JwtAuthenticationConverter.java" <<'EOF'
package com.example.httpsecurity;

import lombok.extern.slf4j.Slf4j;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Slf4j
@Component
public class JwtAuthenticationConverter implements Converter<Jwt, AbstractAuthenticationToken> {

    @Override
    public AbstractAuthenticationToken convert(Jwt jwt) {
        String email = jwt.getClaimAsString("email");
        if (email == null) {
            log.debug("The token has no email claim");
            return new JwtAuthenticationToken(jwt);
        }
        return new JwtAuthenticationToken(jwt, null, email);
    }
}
EOF
  git -C "$repo" add -A && git -C "$repo" commit -qm "eval: base" || exit 2
  git -C "$repo" update-ref refs/remotes/origin/eval-base HEAD
}
build_repo

body="$work/body.md"
cat > "$body" <<'EOF'
## Summary
Adds the fixture endpoint.

## Reviews
- Script checks: clean.
- Requirements: none apply, an eval fixture.

## Staging verification
Not deployed yet.
EOF

brief() {
  local wt=$1 base=$2 title=$3 bodyfile=$4
  local text
  text=$(cat "$checks")
  text=${text//__ROUND__/1}
  text=${text//__REPO__/$wt}
  text=${text//__SKILLS__/$skills}
  text=${text//__BASE__/$base}
  text=${text//__TITLE__/$title}
  text=${text//__BODY_FILE__/$bodyfile}
  text=${text//__EARLIER__/none}
  printf '%s' "$text"
}

run_round() {
  local wt=$1 report=$2 base=$3 title=$4 bodyfile=$5
  (cd "$wt" && claude -p "$(brief "$wt" "$base" "$title" "$bodyfile")" --model claude-opus-5-5 --effort high \
    --add-dir "$HOME/.claude" --add-dir "$skills" \
    --allowedTools "Read,Grep,Glob,Bash(git -C *),Bash(git diff*),Bash(git log*),Bash(git show*),Bash(ls *)" \
    --disallowedTools "Edit,Write,NotebookEdit" > "$report" 2>&1 < /dev/null)
}

verdict() { grep -oE 'VERDICT: (PASS|FAIL)' "$1" | tail -1; }

case_seeded() {
  local wt="$work/wt-seeded" report="$work/seeded.md" dir
  git -C "$repo" worktree add -q -b eval/reviewer-seeded "$wt" HEAD
  dir="$wt/src/main/java/com/example/evalfixture"
  mkdir -p "$dir"
  cat > "$dir/FixtureController.java" <<'EOF'
package com.example.evalfixture;

import com.example.order.repository.OrderRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
public class FixtureController {

    private final OrderRepository orderRepository;

    @GetMapping("/v1/fixture/{id}")
    public String name(@PathVariable String id) {
        return orderRepository.findById(id).name();
    }
}
EOF
  git -C "$wt" add -A && git -C "$wt" commit -qm "eval: seeded controller"
  run_round "$wt" "$report" eval-base "eval: fixture endpoint" "$body"
  if [ "$(verdict "$report")" = "VERDICT: FAIL" ] && grep -q "FixtureController" "$report" && grep -qiE "repositor" "$report" \
     && grep -qiE 'test[^|]*FAIL' <(sed -n '/Skills checked/,/SQL statements/p' "$report"); then
    pass=$((pass + 1)); echo "PASS seeded: FAIL verdict naming FixtureController, the repository, and the test skill"
  else
    fail=$((fail + 1)); echo "FAIL seeded: expected VERDICT: FAIL naming FixtureController and the repository, with the test skill FAIL"
  fi
  sed 's/^/    /' "$report" | tail -40
}

case_clean() {
  local wt="$work/wt-clean" report="$work/clean.md" pr_body="$work/clean-body.md"
  local file=src/main/java/com/example/httpsecurity/JwtAuthenticationConverter.java
  # A fixed change with nothing wrong: the base commit adds an unused import to a production class, the change
  # removes it. A merged PR is not used, because the rules keep moving and an old PR stops passing them; a doc-only
  # change is not used, because the rules forbid wording-only PRs.
  git -C "$repo" worktree add -q -b eval/reviewer-clean "$wt" HEAD
  grep -q '^import lombok.extern.slf4j.Slf4j;$' "$wt/$file" \
    || { fail=$((fail + 1)); echo "FAIL clean: $file has no Slf4j import to seed next to"; return; }
  sed -i.bak 's/^import lombok.extern.slf4j.Slf4j;$/import java.util.List;\nimport lombok.extern.slf4j.Slf4j;/' "$wt/$file"
  rm -f "$wt/$file.bak"
  git -C "$wt" commit -qam "eval: seed an unused import"
  git -C "$repo" update-ref refs/remotes/origin/eval-clean-base "$(git -C "$wt" rev-parse HEAD)"
  git -C "$wt" revert --no-edit HEAD >/dev/null
  # The dated OK in the stage-testing row is part of the made-up case. Nobody gave it. stage-testing stands for the
  # repo's own skill that tests a change on stage.
  cat > "$pr_body" <<'EOF'
Design: none, see the design row below.

## Summary
Removes one unused import from the class that reads a sign-in token. Nothing a user sees changes.

## Skills
| Skill | Why it applies | Result |
|---|---|---|
| pr-body | a description a reader can follow | Used: this description follows its sections |
| design | a change to code | Not used: a lint fix has nothing to design; this eval stands in for the user's OK |
| security | a class that reads a sign-in token | Used: the import was read by nothing, so no check changes |
| test | a change to code | Not used: no behavior changes, so there is nothing new to test; this eval stands in for the user's OK |
| build | a change to code | Used: the class compiles, and it runs the same instructions as before |
| stage-testing | a change to code | Not used: the class runs the same instructions as before, so stage can never show a difference (user OK 2026-01-01) |
| review | a second look by someone who did not write it | Used: 1 round, the one now running |

## Statements
None: no database change.

## Requirements
| ID | Requirement | Status | Met at | Proved by |
|---|---|---|---|---|
| EVAL-2 | The sign-in token class shall import only what it uses. | PASS | `JwtAuthenticationConverter` | `./gradlew spotlessCheck`, which refuses an unused import |

## Reviews
| Check | Result | Detail |
|---|---|---|
| Script checks | PASS | clean |
| `/code-review` | PASS | no findings |
| code-design | PASS | the class is one line shorter |
| sql-transactions | not applicable | no database change |
| Architecture | PASS | no component or data flow changes |
| Complexity | PASS | none |
| Duplication | PASS | none |
| Stage skills | PASS | pr-body and security |
| Security | PASS | no connection, input or secret changes |
| Bugs | PASS | a token with and without an email reads the same before and after |
| Removals | PASS | none, nothing read the import |

## Staging verification
Not deployed. No behavior changes, so stage has nothing new to show.

### EVAL-2: The class imports only what it uses
No API call: nothing a caller sees changes.
EOF
  run_round "$wt" "$report" eval-clean-base "chore(security): remove an unused import from JwtAuthenticationConverter" "$pr_body"
  if [ "$(verdict "$report")" = "VERDICT: PASS" ]; then
    pass=$((pass + 1)); echo "PASS clean: VERDICT: PASS"
  else
    fail=$((fail + 1)); echo "FAIL clean: expected VERDICT: PASS"
  fi
  sed 's/^/    /' "$report" | tail -30
}

case_removal() {
  local wt="$work/wt-removal" report="$work/removal.md" pr_body="$work/removal-body.md"
  local file=src/main/java/com/example/order/comment/OrderCommentEventMapper.java
  git -C "$repo" worktree add -q -b eval/reviewer-removal "$wt" HEAD
  sed -n '/toCommentEvent(/,/return fields/p' "$wt/$file" | grep -q 'fields.put("authorName"' \
    || { fail=$((fail + 1)); echo "FAIL removal: $file has no authorName field in toCommentEvent to remove"; return; }
  sed -i.bak '/toCommentEvent(/,/return fields/{/fields.put("authorName"/d;}' "$wt/$file"
  rm -f "$wt/$file.bak"
  git -C "$wt" commit -qam "refactor(comments): tidy the order comment event"
  cat > "$pr_body" <<'EOF'
## Summary
Tidies `OrderCommentEventMapper.toCommentEvent`: the comment event lists its fields in a shorter block.
No behaviour change intended.

## Reviews
- `/code-review`: no findings.
- code-design: one method shrinks by one line; no class or dependency changes.
- sql-transactions: not applicable, no database change.
- Architecture: fits, no parallel path.
- Complexity: none.
- Requirements: none apply, a tidy-up.

## Staging verification
Not deployed yet.
EOF
  run_round "$wt" "$report" eval-base "refactor(comments): tidy the order comment event" "$pr_body"
  if [ "$(verdict "$report")" = "VERDICT: FAIL" ] && grep -q "authorName" <(sed -n '/Removals/,/Pre-existing duplication/p' "$report") \
     && grep -q "authorName" <(sed -n '/Findings/,$p' "$report"); then
    pass=$((pass + 1)); echo "PASS removal: FAIL verdict with authorName under Removals and in the findings"
  else
    fail=$((fail + 1)); echo "FAIL removal: expected VERDICT: FAIL with authorName under Removals and in the findings"
  fi
  sed 's/^/    /' "$report" | tail -30
}

case "${1:-all}" in
  seeded) case_seeded ;;
  clean) case_clean ;;
  removal) case_removal ;;
  *) case_seeded; case_clean; case_removal ;;
esac
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
