
# Architectural Code Design & Testability

Analyze code and suggest improvements based on SOLID principles, DRY, and testability patterns.

## When to Use This Skill

✅ Before writing tests - make code testable first
✅ Code review for architectural issues
✅ Refactoring for maintainability
✅ Reducing code duplication
✅ Breaking down large classes/methods

## Quick Reference

This skill covers four main areas:

1. **[SOLID Principles](code-design-solid.md)** - Single Responsibility, Open/Closed, Liskov Substitution, Interface Segregation, Dependency Inversion
2. **[DRY Patterns](code-design-dry.md)** - Identifying and eliminating code duplication
3. **[Testability Patterns](code-design-testability.md)** - Making code easy to test with mocks
4. **[Refactoring Guide](code-design-refactoring.md)** - Checklist and suggested refactorings

## No single-use private methods

A private method called from exactly one place is inlined into its caller. Splitting one short flow across two
methods makes the reader jump to follow it and adds a name that explains nothing the code doesn't.

```java
// BAD: companyRoles exists only to be called once from customClaims
public CustomClaims customClaims(String email) {
    Map<String, String> companies = companyRoles(email);
    return new CustomClaims(companies);
}
private Map<String, String> companyRoles(String email) { ... }

// GOOD: one method, read top to bottom
public CustomClaims customClaims(String email) {
    String normalizedEmail = email.toLowerCase(Locale.ROOT);
    List<StoreMember> memberships = storeMemberRepository.findByEmail(normalizedEmail);
    Map<String, String> companies = new HashMap<>();
    for (StoreMember membership : memberships) { ... }
    return new CustomClaims(companies);
}
```

Extract only when the code is reused, or when the caller would otherwise exceed one screen.

## Name by what it means, the same name in every layer

Name a value for what it means to the reader (its purpose), not for its container or the first thing it
held. Once named, the same concept keeps that name everywhere it travels: local variable, record field,
constant, JSON key, column, event field. Only the case changes with the convention of each layer.

```java
// BAD: one concept, three names; "companies" says nothing about the roles it holds
Map<String, String> companies = ...;              // service local
record CustomClaims(Map<String, String> companies) // record field
String COMPANIES_CLAIM = "companies";             // token claim

// GOOD: company id -> role id is "company roles" in every layer
Map<String, String> companyRoles = ...;
record CustomClaims(Map<String, String> companyRoles)
String COMPANY_ROLES_CLAIM = "company_roles";     // snake_case, like the identity provider's own claims
```

When a name changes, rename it in every layer in the same change, including tests and docs. A reader who
greps the name finds every place the concept lives.

## Flat control flow: no nested ifs, no else

Guard clauses return early. An `if` never sits inside another `if`, and there is no `else`.

```java
// BAD
if (target == RefundStatus.APPROVED) {
    if (current != RefundStatus.PENDING) {
        return false;
    }
    repository.updateWhereStatus(tx, mapper.applyApproval(refund, now), current);
    return true;
} else {
    ...
}

// GOOD: the rule is a method on the enum, checked once; the rest is a straight line
if (!current.canMoveTo(target)) {
    return false;
}
RefundsRecord answered = mapper.applyStatus(refund, target, now);
repository.updateWhereStatus(tx, answered, current);
return true;
```

A set of allowed moves between states is a method on the state enum (`canMoveTo`) or an `EnumMap`, not a tree of
conditions.

## A question about one record belongs on its model

A method that only answers something about one record's own state is not a service method.

```java
// BAD: a service interface that takes the record and asks about it
boolean isClosed(RefundsRecord refund, OffsetDateTime returnDate, OffsetDateTime now);
boolean isInactive(RefundsRecord refund);

// GOOD: the model the mapper builds carries it; the time comes in as a value
Refund refund = refundMapper.toModel(record);
if (refund.isInactive() || refund.isClosed(returnDate, now)) { ... }
```

The generated jOOQ record cannot carry methods without a generator change, so the model is a small Java record
the mapper builds. Extend an existing model of the entity before adding one.

No service has a `boolean isX`, `hasX` or `canX` method. The question goes on the model of the record that holds
the data, and the caller passes in what the request already loaded. Do not add a service or a lookup only to answer it:

```java
// BAD
boolean isReceiver(DSLContext db, RefundsRecord refund, Long customerId);

// GOOD: the refund and the caller's customer are already loaded; the model answers
if (!refund.isFor(customer)) { ... }
```

## A change to one record's state is a method on its model

The model owns its transitions as well as its questions. A transition checks its own rules, throws the existing
error code when they refuse, and returns the next state of the model. It saves nothing. The method is named for the
state it returns, like `list.reversed()` or `date.plusDays(1)`, so a caller doesn't read it as an action with side
effects. The time comes in as a value.

```java
// BAD: the service asks the model, then builds the next state itself
if (!order.isEditable()) { throw ...; }
OrderSubmissionsRecord submission = orderMapper.toNextRecord(order, lines, current, now);

// GOOD: the model decides; the service saves what comes back
Order submitted = order.submitted(now);
orderRepository.insert(tx, orderMapper.toRecord(submitted.latest()));
orderRepository.update(tx, orderMapper.toRecord(submitted), ORDERS.STATUS.eq(order.status().getValue()));
```

Each rule lives on the model whose data it reads. An order's rules read order and submission data; a customer's
rules read customer data. One model does not hold another entity's model to check its rules: the service loads
each model and asks each its own question (`customer.requireActive(now)`, then `order.submitted(now)`).

## New services work with service models

A new service takes and returns a service model of the entity, not the jOOQ record. The repository returns the
record, a mapper builds the model (and the record again for a write), and the model carries the entity's own
state questions (see above). The model holds every field of the entity, so it is not an operation-specific DTO.
Existing services move to models when they are changed for another reason, or in a
restructuring PR the user approved for that purpose.

```java
// Repository: records in and out
RefundsRecord findById(DSLContext db, String id);

// Mapper: record <-> model
RefundModel toModel(RefundsRecord record, OrderDeadlines deadlines);

// New service: works with the model
RefundsRecord record = refundRepository.findById(tx, id);
RefundModel refund = refundMapper.toModel(record, deadlines);
refund.requireActive(now);
```

## Store each fact once; derive the rest

A value that can be worked out from stored data is a method on the model, not a column kept in step by hand. A copy
kept for speed is a read model with one writer, named for what it means, and only after a measured need.

```java
// BAD: customers.order_status, a copy of the order's status written from seven call sites
orderRepository.updateCustomerOrderStatus(tx, customerId, status);

// GOOD: the answer comes from the data that owns it
OrderStatus seen = order.latest().seenByCustomer();
```

## Services return models; controllers build the API types

A service returns the domain model (`Order`, `Submission`), not an OpenAPI-generated type. The controller turns it
into the response through a response mapper. A change to the API shape then touches the mapper, not the service.

## Side effects are events written in the transaction

An email or another module's reaction to a change is an outbox event (`OutboxPublisher`) written in the same
transaction as the change, handled by its own handler. A service does not call a notifier directly after commit:
a direct call can be lost, makes the request wait on the provider, and pushes data out of the transaction
through holder variables. A write that must succeed or fail with the change (it changes another row's state) stays
a write in the transaction, not an event.

## A status that lists filter on is stored

This is the exception to "derive the rest". A row's own state that a list filters, sorts or pages on is a stored status, moved by
one writer: a scheduled job, or the write that changes it. Worked out from a date on read, it needs a copy of the rule
in every query. A status that sums up other entities' rows stays derived, in one query: a shipment's status comes from
its orders and parcels.

```java
// BAD: "overdue" is pending plus due_date < now, repeated in each list, count and filter
dsl.selectFrom(INVOICES).where(INVOICES.STATUS.eq("pending")).and(INVOICES.DUE_DATE.lt(now));
// GOOD: an hourly job moves the invoice to OVERDUE; lists filter on the column
dsl.selectFrom(INVOICES).where(INVOICES.STATUS.in(statuses)).and(INVOICES.DELETED_AT.isNull());
```

## Replacing something deletes the old one

A change that replaces an implementation is finished when the old one is gone: its methods, readers, tests and
endpoints. The old one stays only while a named step still needs it, then goes at once: the web app's move, a data
migration (sql-transactions rule 16), or the other service's release.

BAD: products by id added, with the endpoints by product name kept "for compatibility" and no date.
GOOD: products by id added; the endpoints by name go in the PR right after the web app's move.

## Nothing that no one uses

- **A new class has a production caller in the same PR.** A class only its own test calls waits for the change that calls it.
- **No setting for behaviour that is always on.** An on/off setting exists only when an environment needs it
  off. Timeouts, limits and intervals are always settings (the `build` skill).
  BAD: `if (properties.isStockCheckEnabled()) { order.requireInStock(stock); }`
  GOOD: `order.requireInStock(stock);`
- **Name the check that exists before adding one.** Read the comparison or matcher that already does the job, and name the
  case it misses. BAD: a second line matcher beside the invoice check. GOOD: "The invoice check matches on product number
  alone, so repeated numbers pass; fix its key."

## Formats stay at the edge

- **Jackson is used only in mappers.** Any other class asks a mapper for a typed value.
  BAD: `JsonMapper.shared().readTree(policy.toJson())` in a policy class. GOOD: `policyMapper.toReads(policy)`.
- **A module takes a neutral type, not another module's wire format.** Only the mapper that converts it knows the format.
  BAD: `toRecord(message, payload, String traceparent)`. GOOD: `toRecord(message, payload, TraceOutbox trace)`.

## A request says each thing once

- The caller's company comes from the request's context header, never from the path.
  BAD: `PUT /v1/orders/{o}/shipments/{id}/acknowledgements/{companyId}`
  GOOD: `POST /v1/orders/{o}/shipments/{id}/acknowledgements`
- A request that names a saved resource repeats nothing that resource holds, so no conflicting pair can be sent.
  BAD: `{ "order_id": "...", "line_ids": ["..."] }` with a `400` when both are sent. GOOD: `{ "order_id": "..." }`.

## An error message names its own cause

Each cause has its own constant, because two refusals that share one share its wording. A message the customer reads says
what they can do and never names a provider (Stripe, Mailgun, S3). The provider goes in the log.

```java
// BAD: the customer owes an invoice, yet the refusal says no credit is left
throw new PaymentRequiredException(CREDIT_CODE, ApiErrorMessages.NO_CREDIT_LEFT);
// GOOD
throw new PaymentRequiredException(INVOICE_CODE, InvoiceErrorMessages.EARLIER_INVOICE_UNPAID);
```

BAD: "Billing is unavailable while Stripe is not responding." GOOD: "Billing is unavailable right now. Try again shortly."

## Permissions are checked by annotation, never in code

A permission check is `@PreAuthorize("hasPermission(#companyId, 'company', '<permission>')")` on the controller
method, as every endpoint does. No service, mapper or controller body calls `permissionEvaluator.hasPermission(...)`.
A caller without the permission gets the annotation's `403`.

## One version of each repository method

Never a pair like `findByEmail(String)` and `findByEmail(DSLContext db, String)`. Keep the one taking the
`DSLContext` (callers pass `dsl` or `tx`) and change the existing callers. When you find such a pair, fix it in the
change that touches it.

Before adding a repository method, find the existing one that returns the same rows and use it. A large repository
(`OrderRepositoryImpl` is very large) is a sign of near-duplicate reads; a new method needs a reason.

## Javadoc: one short sentence, or none

Javadoc goes on an interface method only when its name does not say what it does, and then it is one short
sentence. No business rules in prose (they live in the spec and the requirements), no "Reads on `db`", no
`@param` that repeats the type, and none on implementations or obvious methods.

When there is Javadoc, it is standard Javadoc:

- **The summary is one sentence in the third person, starting with a verb, ending with a period:** "Returns the
  refund's current status." A boolean starts "Returns whether …". Not a noun phrase ("The enabled
  memberships of the email"), not a note to the reader ("{@link #findByEmail} on the caller's handle").
- **Code is `{@code …}`, links are `{@link …}`:** no Markdown backticks or `**bold**` inside `/** */`.
- **Block tags only for a contract the signature does not show:** `@throws NotFoundException if …` when the method
  throws instead of returning empty, `@return` only when the summary does not already say it. No `@param` that
  repeats the parameter's name or type.

```java
// BAD: a noun phrase, Markdown, a second sentence of narration
/** The enabled memberships of the email, across all companies. Reads on `db`. */
List<StoreMember> findByEmail(DSLContext db, String email);

// GOOD: no Javadoc, the name says it
List<StoreMember> findByEmail(DSLContext db, String email);

// GOOD: the contract is not in the name
/** Returns the refund, or throws {@link NotFoundException} when it does not exist. */
RefundsRecord findById(DSLContext db, String id);
```

This applies to Javadoc a change adds or edits. Existing Javadoc is fixed when its method is touched.

## A list without pagination is an array

A response that returns every item, with no cursor or page, is a JSON array of the item schema. No
`XList` wrapper object (`{data: [...]}`) and no generated `XList` type in Java: the controller and the
service return `List<X>`. A wrapper is only for a paginated list, where it carries the cursor
(`PaginatedXList`).

```yaml
# BAD
'200': {content: {application/json: {schema: {$ref: '#/components/schemas/OrderRefundList'}}}}
# GOOD
'200': {content: {application/json: {schema: {type: array, items: {$ref: '#/components/schemas/OrderRefund'}}}}}
```

## Files stay small

A production source file holds at most 200 lines, not counting `package` and `import` lines. A file already over
the limit may not grow: a change that adds lines to it takes the same number out, or moves the new code to a new
class. The PR that touches an old large file also splits it, in its own commits. New error constants go in a per-area class in
`com.example.models.exception` (for example `OrderErrorMessages`), not in `ApiErrorMessages`.

## Review checklist

A review walks this list item by item and reports PASS or FAIL for each. A section that is not named in the report
was not checked.

1. DRY: an existing class, repository method or helper already does it (grep first).
2. SOLID: one reason to change, interfaces injected, no more than 5 dependencies. A service that runs one
   entity's whole lifecycle may go above 5 when each dependency is a separate concern; the PR names the exception
   and why. No class grows past 5 without that note.
3. No single-use private methods.
4. Names say what the thing means, the same in every layer.
5. Flat control flow: no nested ifs, no else.
6. A question about one record, or a change to its state, is a method on its model, not a service `isX`,
   `hasX` or `canX`, and not a mapper building the next state.
7. A new service works with a service model, not the jOOQ record.
8. Permissions are an annotation, not a call in code.
9. Each repository method exists once.
10. Javadoc is one standard sentence, or none.
11. Files stay at 200 lines.
12. Each fact is stored once; a derived value is a model method, not a column kept in step by hand. The exception is
    item 15.
13. Services return models; controllers build the API types.
14. Side effects are outbox events written in the transaction, not direct calls after commit.
15. A row's own status that lists filter on is stored and has one writer. One that sums up other entities' rows is derived.
16. What a change replaces is deleted, or the PR names the step it waits for: the web app, a data migration or a release.
17. No class without a production caller, no setting for always-on behaviour, no second check beside an existing one.
18. Jackson stays in mappers, and no signature carries another module's wire format.
19. The company comes from the request's context header, and a request repeats nothing a saved resource holds.
20. Each refusal names its own cause, and no customer message names a provider.

BAD: "code-design: looks fine."
GOOD: "code-design: 1 PASS, 2 PASS, 6 FAIL (`isReceiver` on the service), 9 PASS, 11 PASS."

## How to Use This Skill

1. **Read the class** to analyze
2. **Check against principles** in the reference guides
3. **Identify violations** (duplication, SRP, testability issues)
4. **Suggest specific refactoring** with before/after code
5. **Explain testability benefit** of each change

For detailed examples and patterns, see code-design-solid.md, code-design-dry.md, code-design-testability.md and code-design-refactoring.md.

## Value Types: Make Wrong Calls Uncompilable

**Group values that travel together, and only those.** `ShipmentMove(fromShipmentId, toShipmentId)` with `reversed()`
stops a from/to swap at the call site. The order id is not part of it: it is *what* moves, not *where*,
so it is a separate argument (`moveOrder(tx, orderId, move)`). Don't let a flag describing an outcome
(`fromShipmentEmptied`) leak into the value either.

**A choice that decides other fields is a sealed type, not an enum plus nullable params.**

```java
// BAD — nothing stops MANUAL with a suggestion id, or SUGGESTED without one
move(tx, companyId, orderId, move, ShipmentLineSource.MANUAL, suggestionId);

// GOOD — the case sets the persisted enum; only Suggested carries an id
public sealed interface MoveSource {
    ShipmentLineSource type();
    record Suggested(String suggestionId) implements MoveSource { ... SUGGESTED }
    record Manual() implements MoveSource { ... MANUAL }
}
```

The enum stays as the column's wire value; the sealed type only chooses it.

**Keep "how" and "who" apart.** The actor is not part of `MoveSource`: a system-driven move from a
suggestion would be `Suggested` with no user. Pass `actor` as its own argument, read once by the caller —
never `SecurityUtils.getSubjectFromJwt()` deep inside a shared service (same rule as `Clock`). Type the
actor (`User(subject)` / `System`) only when a system actor actually exists.
