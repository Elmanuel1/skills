# Planning Questions: Ask Only What Is Not Already Decided

Before asking the user anything during planning or design, look for the answer in, in this order:

1. The standing answers below.
2. The repo's CLAUDE.md rules and the project memory.
3. The ADRs and `decisions.md` files under `.specs/`, on `main` and in open PRs that change `.specs/`
   (`gh pr list --state open --search "docs OR spec"`, then `gh pr diff <n>`): a decision can be agreed and pushed
   before it merges, and a worktree cut from `main` won't have it.

When one of them settles the question, apply it, name the source in one line of the plan or spec, and do not ask.
Ask only decisions none of them settles, one at a time, with a recommendation.

## Standing answers

- **A production file over 200 lines (excluding imports) never grows, in any PR on its own.** Net lines must stay
  at or below `main`. "Later PRs delete more" does not count; no raising the file-size baseline, no compacting
  code or trimming comments to make room. When a change must touch such a file, the same PR splits a cohesive part
  out first, in its own commits, and the change lands in the new small file. Do not ask the user.
- **A resource the caller has no relation to is `404`** (a foreign, merged or deleted id), so it never appears to
  exist. A caller acting within its own company whose role lacks the permission
  keeps today's `403 insufficient_scope`: the resource is theirs to know about, and the web app can tell them to
  ask an admin.
- **Access checks read nothing the policy or the caller does not use.** No extra statement, row, join or relation
  lookup; whole rows stay (no narrow records).
- **The API returns stored facts; the web app derives what it can from data it already loads.** Before adding a
  field the API works out on read (a count, a flag, a "changed since", a status derived from other fields), check
  whether the web app already has its inputs on that page, or gets them in one call for the page. If it does, the
  API adds nothing. A derived field goes on the API only when the client would need a call per row (a list
  spanning many orders) or cannot read the inputs at all (a caller with no account). A field already in the spec
  is not a reason to compute it.
- **The identity provider in use is the only one.** No feature issues its own sign-in codes, passes, session tokens or
  signing secrets. Anyone who must prove who they are, a guest without an account included, signs in through
  it, and the API reads the same token as every other call.
  What they may do is decided by account membership at the service layer, and a user type in the token
  when a kind of user needs telling apart. The one exception is a single-purpose signed link that does one thing
  and is not an identity, such as an unsubscribe link.
- **Extend an existing resource before adding a parallel one.** Customers (with their `tag` and `source`), orders,
  products and suppliers already exist. A new kind of customer is a customer with a tag, not a new
  customer API. Look in every OpenAPI file, not only the one the change edits.
  A new resource is allowed only when `decisions.md` names the existing one and says why extending it fails.
- **Hiding data the caller can find in one search is not a moat.** Do not mask, lock or gate a field (an email, a
  phone) when the caller already sees enough to find it elsewhere (the person's name and company). If a caller
  copies what they were shown, that is their issue; protect the paid feature by what it does, and add a cheap limit such as a cap on adds only once copying is seen.
- **Best practice decides infrastructure and security choices, least privilege first.** Network reach, IAM scope, TLS,
  access paths and authentication follow the AWS Well-Architected security pillar, NIST or OWASP (the `security`
  skill's checklist). Apply the least-privilege answer and cite it in one line. Ask only about a trade-off no practice
  settles, such as cost.
- **A service reads its secrets from environment variables, and exports metrics without choosing where alarms live.**
  How the deployment fills a variable is the deployment's concern. Name each signal and its threshold in the docs, so
  any backend can alarm on it. The `security` checklist holds both rules (A2, L4).
- **A log line's level says who must act.** `ERROR`: a person must act. `WARN`: handled, but degraded. `INFO`: one line
  per business event or state change, including a refusal the caller can fix (a declined card, a 4xx). `DEBUG`:
  internals and configuration. A rejection is not `ERROR` by default.
- **A product that follows a hosted service matches what that service does.** A self-hosted version follows the hosted one, so
  read the provider's docs or probe the service, copy its behaviour and cite the source in one line. Ask only what neither
  settles. Paid probes follow the $20 limit in `sdlc`, "When to ask the user".
- **Work that runs per session gets infrastructure on demand.** A sandbox, worker or agent run starts with its work and
  stops when idle. A design that adds a server, pool or database that stays up states its idle cost per month and why
  it has to stay up.
  BAD: a pool that is always on, with no work for it when idle.
  GOOD: "The sandbox starts for its session and stops when idle. Idle cost: $0 a month."
- **A session's sandbox belongs to that session only.** Never share one host between sessions to cut cost. A design that
  needs a shared host names the sessions it serves and asks the user first.
