# Read the dependency docs

Every fact the design takes from a dependency comes from that dependency's published documentation, read during
this design. Memory, source code, a spec, a README in our repo and an earlier design are not the documentation: they
can point at the page to read, never replace it. Do this before any design is proposed or planned, and again for each
dependency the grill adds.

A **dependency** is each external API, SDK, service, Helm chart, CLI or platform feature the design relies on, at the
version the design will run (Stripe Billing, the Anthropic Messages API, an AWS service such as ECS or EFS, a
Kubernetes add-on such as Karpenter or Cilium, a runtime such as gVisor, Docker, `gh`). Our own code is covered by the
grill's reuse audit and the plan audit's inventory, not here.

## Quickstart

1. List the dependencies from the idea and the industry-practice pattern: each one with the version or plan in use.
2. For each one, find its published docs: the reference and guides for that version, the limits or quotas page, the
   troubleshooting or known-issues page, and the release notes since the version we pin.
3. Read them through the checklist below. Each fact the design relies on becomes one row in `dependencies.md`.
4. Where the docs do not cover an item, say so in the row (the pages searched), then verify it by a probe or record
   an accepted risk, as the [grill-me](grill-me.md) ledger rules say.
5. Present the rows with the design. A design choice that a row contradicts goes back to the grill.

## Checklist, per dependency

| Item | What the docs must answer for this design |
|---|---|
| Contract | the calls, fields, options and defaults the design uses; the version; deprecations and their dates |
| Edge cases | empty and maximum inputs, sizes and counts at the documented limit, two callers at once, ordering, eventual consistency, time zones and clocks, regional differences |
| Failure modes | each error and status it returns, timeouts, partial success, what happens to callers when it is fully down |
| Limits and quotas | per-account, per-region and per-resource caps, rate limits, which are soft (raised on request) and which are hard, and the price past the plan's cap |
| Scalability | how it behaves at the design's target numbers and at ten times them: throughput per unit, how and how fast it scales (cold start, provisioning delay), and the first limit the target hits |
| Retries and restarts | which errors are safe to retry and the documented backoff; idempotency keys and their window; delivery guarantees (at least once, ordering); what a restart, upgrade or eviction on either side does to in-flight work and saved state; draining and termination grace |

An item that does not apply says so in one line with the reason ("no state kept between calls, so restarts lose
nothing"). An item left out was not checked.

## Recording a fact

One fact per row, in the [grill-me](grill-me.md) ledger format. The Evidence cell holds the page URL (with its
anchor when the page has one), the date it was read, and the sentence quoted:

```
| 4a | Amazon EFS throughput | Bursting throughput covers 200 workers reading at start-up | https://docs.aws.amazon.com/efs/latest/ug/performance.html, read <YYYY-MM-DD>: "<the sentence quoted>" | ✅ VERIFIED |
| 4b | Amazon EFS, ECS task restart | A task restarted mid-write leaves no partial file another task reads | not documented on the EFS performance and ECS task-lifecycle pages, read <YYYY-MM-DD>; probe: <command and output> | ✅ VERIFIED |
```

BAD: "EFS scales with use; ECS restarts a failed task on the same mount." Taken from memory, no source, no date, and
it says nothing about how far it scales or what the restart does to a file being written.

GOOD: rows 4a and 4b above, one per checklist item, each with its page, date and quote or probe.

## After the design

The build stage reads these docs again only where the code departs from the design: a call, option, version or
behaviour `dependencies.md` does not cover. Where the code follows the design, its rows stand.

## Review checklist

- [ ] Every dependency the plan uses has rows in `dependencies.md`.
- [ ] Each row cites a published documentation URL and the date it was read, or names the pages searched and the
      probe or accepted risk that settled it.
- [ ] Every checklist item is covered or marked not applicable with a reason, for every dependency.
- [ ] No row cites only memory, source code or our own spec.
