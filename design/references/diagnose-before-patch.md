
# Diagnose before you patch

The job is to find out why the code resists the change, not to make the change fit.

## 1. Stop signals

Stop and diagnose, instead of coding around it, when a change needs any of:
- a wrapper or pass-through method that exists only to reach something
- editing a frozen ArchUnit entry, a baseline or a ratchet so the change fits
- swapping or routing dependencies to stay under a count or size limit
- putting logic in a class because it already has the dependency, not because it owns the concern
- the same fix in two places, or an `if (kind A) … else (kind B)` repeated across methods
- a brief that says "keep X from growing" or "don't touch Y", when the change obviously needs X or Y

Limits (dependency count, file size, frozen rules) are symptoms. Never make the number fit; find out why the
class is over it. For a file over 200 lines, follow the `large-files` skill.

## 2. Diagnose with evidence

Before proposing code:
1. **Inventory.** List every place the behaviour and its rules live today, with `file:method`. Find every copy,
   not just the one in front of you.
2. **History.** `git log` the class (and count its dependencies and lines at each step) to see what each change
   added and when it went wrong.
3. **Root cause.** Name it in general design terms and keep it separate from the symptoms:
   - rules outside the object that owns the data (an anemic model; services ask "may I?" instead of telling)
   - branching on type instead of polymorphism (parallel implementations behind a router)
   - low cohesion (one class with several reasons to change)
   - side effects wired in directly instead of announced as events
   - API types inside services instead of at the edge
   - helpers split off to meet a limit instead of along a real boundary

## 3. Design from the real code

- Use the real class names, rules and error codes from the inventory. No placeholder code, no "e.g. FooService".
- Put each rule on the object that owns the data it reads. Services load, call and save.
- Show what disappears, and what each remaining class depends on.
- Give options with trade-offs and a recommendation. Say where a textbook practice conflicts with a rule the
  team already enforces.

### Repository boundary: things that go together share a repository

One repository per aggregate, not per table. Tables that are created, changed and read together belong to one
repository, owned by the aggregate root. Example: an order and its payments. A payment is created only by
paying the order, its state changes with the order's status, and nothing else creates it. So
`OrderRepository` loads an order with its latest payment and saves the two together.

A table gets its own repository only when it has its own lifecycle: it is created or changed independently of
any parent, or other features read it on its own. The same query never lives in two repositories.

## 4. Ask before restructuring; never work around silently

If the root cause is outside the task, report the diagnosis with its evidence and ask before redesigning. Do not
quietly expand scope, and do not quietly patch around it. A held change with a clear diagnosis beats a merged
workaround.

When briefing another session or agent to write code, tell it to run this skill first and to report structural
problems instead of fitting around them.

## Output

Share the diagnosis with the user in the reply, never only in a file or a question box:
1. Rule or behaviour inventory (table: rule, where it lives today)
2. How it got here (history)
3. Root cause vs symptoms
4. Proposed design, sketched with the real names
5. Decisions the user needs to make
