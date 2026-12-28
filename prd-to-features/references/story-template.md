# Story file template (use verbatim)

The Story file's job is to make the work pickup-able by any engineer
without follow-up questions to the author. That means: clear language (no
shorthand), success criteria phrased as binary observable outcomes, and a
test plan concrete enough that the engineer can copy-paste commands to
verify their own work. If a Story file can't be handed to a stranger and
shipped end-to-end, it isn't done.

```markdown
# {Story Title — written as a sentence, not a label}

**Epic:** {EpicKey}: {EpicTitle}
**Jira:** {StoryKey}
**Repo:** {repo name}
**Branch base:** {branch this Story should be built off}
**File changes:** {N} new, {M} modified
**Estimated:** {N} days
**Status:** todo

## Goal
{One paragraph — what this Story accomplishes and why. Plain English, no
jargon. A new joiner should understand it without reading the PRD.}

## User-visible behavior
{What changes for the end user when this ships. If no user-visible change
(pure infra/migration), say "No user-visible change — infrastructure for
X" and explain what X enables.}

## Source files affected
- `relative/path/file.ts` — NEW — {what it does, why it's new}
- `relative/path/other.tsx` — MODIFIED — {what changes and why}
- `relative/path/migrations/V42__add_x.sql` — NEW — {what it migrates}

## Success criteria
Each criterion is a binary, observable outcome. If a human can't say
"yes/no, this is satisfied" by looking at the running system, the
criterion is too vague — rewrite it.

1. {Specific outcome 1, written as a complete sentence}
2. {Specific outcome 2}
3. {Specific outcome 3}

## Test plan
The engineer who builds this Story uses this section to verify their own
work end-to-end before opening a PR. Reviewer uses it to verify nothing
regressed.

### Automated tests
- `path/to/test_file.spec.ts` — {what the test asserts}
- `path/to/other_test.kt` — {what the test asserts}

### Manual API verification
Concrete steps with copy-pasteable commands. Replace `{ENV}` with `staging`
or `local` as appropriate.

**1. Get an auth token:**
Use the **get-test-token** skill — pass the test username/email and
password for the role you need (e.g. a customer account, a staff account, an
admin account). The skill handles the provider-specific exchange and
prints the JWT plus an `export ACCESS_TOKEN=...` line you can paste.

Example invocation: "Use get-test-token with email
`customer-test@example.com` for staging Supabase."

If get-test-token isn't installed, fall back to the project's auth flow
inline (Supabase example):
```bash
curl -X POST 'https://{ENV}.supabase.co/auth/v1/token?grant_type=password' \
  -H 'apikey: ${SUPABASE_ANON_KEY}' \
  -H 'Content-Type: application/json' \
  -d '{"email":"customer@acme.com","password":"..."}'
```

**2. Call the new/changed endpoint:**
```bash
curl -X POST 'https://{ENV}.example.com/v1/{endpoint}' \
  -H 'Authorization: Bearer ${ACCESS_TOKEN}' \
  -H 'Content-Type: application/json' \
  -d '{"...example payload..."}'
# Expected: HTTP 200 with body { ... example response ... }
# Expected on failure path: HTTP 4xx with body { "error": "..." }
```

**3. Verify database state:**
```sql
-- Check the row was written as expected
SELECT id, customer_email, status, customer_user_id, viewed_at
  FROM returns
  WHERE id = '<RETURN_ID>';
-- Expected: status = 'viewed', customer_user_id IS NOT NULL,
-- viewed_at within the last minute.
```

### Manual UI smoke test
Numbered steps a non-engineer could follow.

1. {Step 1 — exact action and expected result}
2. {Step 2}
3. {Step 3}

### Edge cases to verify
- {Edge case 1 + how to trigger it + expected behavior}
- {Edge case 2}

## Tasks
1. **{Task title written as the PR title}** ({TaskKey}) — ~{N}h
   - {one or two bullets describing what to do, what to test}
2. **{Task title}** ({TaskKey}) — ~{N}h
   - {one or two bullets}

## Definition of done
- [ ] All Success criteria above are observably satisfied in staging.
- [ ] Automated tests in the Test plan all pass in CI.
- [ ] Manual API + UI verification steps were run by the author and
  attached output (or screenshots) in the PR description.
- [ ] Reviewer ran at least one manual verification step independently.
- [ ] No new ACCEPTED-RISK rows added to `dependencies.md` without an
  explicit decision to ship anyway.

## Dependencies
- Blocks: {Story keys this enables}
- Blocked by: {Story keys that must land first}
- External (from PRD ledger): {row #s in dependencies.md this Story relies on}

## Related decisions (from decisions.md)
- {Decision row this Story implements, copied verbatim}

## Open risks (from dependencies.md)
- {ACCEPTED-RISK rows that affect this Story, if any — copied verbatim so
  the on-call engineer who picks up this Story knows what they're shipping}
```
