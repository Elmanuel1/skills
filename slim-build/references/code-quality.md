# Code quality

The standard for design, build and review. A reader should see from the file names where a rule lives, and a new
requirement should land in one place.

## Pick the structure from the problem

| The task has | Use | Shape |
|---|---|---|
| HTTP, rules and stored data | a folder per layer, with a folder per entity inside | `apis/order`, `services/order`, `repositories/order`, `models/order`, with the rules on the model |
| A file or stream turned into a result | functional core, thin shell | read -> parse -> pure functions -> print |
| An outside system: payment, email, another API | port and adapter, for that system only | the core owns the interface, the adapter implements it |
| Behaviour that differs by type or plan | strategy, or a sealed type with an exhaustive switch | one class or case per variant |
| A record that moves between states | one type per state, see `references/typed-states.md` | `pending.settle()` returns `Settled`; an illegal move does not compile |
| Money that is held, moved or returned | a double-entry ledger, see `references/ledger.md` | one ledger service writes balanced entries and the balance |
| Another part must react to a change | an event saved with the change | the writer does not know who listens |

- Start with the first row that fits, and add another only for a requirement `R<n>` you can name. A pattern with no
  requirement behind it is a fault, the same as a missing one.
- Dependencies point inward. The model imports no framework, HTTP or storage code. A service imports no web type.
- A service uses exactly one repository, its own entity's. It reaches another entity through that entity's service.
  Records that are always saved together, such as an order and its lines, share one repository.
- A service method is a whole action, such as `receive(event)`. When another service must call `findForUpdate`, `apply`
  and `save` in the right order, the action is in the wrong service: move it to the one that owns the changed state.
- When the starter code already has a structure, follow it.

## Write it to be read

A reader who knows the task, and has never seen the code, follows a method once from top to bottom, and opens no other
file to do it. Code that has to be explained is not finished.

1. **Say the method in plain words first:** "find what is saved, work out what changes, save it, answer". The code has
   the same steps, in the same order, with a blank line between them.
2. **Name what a value holds, not its part in the machinery.** `existingPayments`, `accountBalances`,
   `refusedPayments`. Not `prepared`, `context`, `result`, `wrapper` or `holder`.
3. **One word has one meaning.** When `record` is the read, the decision and the answer, rename two of them.
4. **A name promises only what happens.** A method that works something out in memory is not called `save` or `record`.
5. **Plain before clever.** Use a loop when the reader has to stop at `forEach(x::y)`. Use what the framework has before a
   helper of your own. Add no type whose only job is to carry values from one method to the next line.
6. **Faster but harder to read needs a measurement.** Keep it inside one method, and say in one line why it is there.
7. **A simpler version keeps every check.** List what the old code refused or guarded, and keep the test of each. When a
   check goes, say so and why.

Then read the method aloud, using only its names. Where you have to add an explanation, change the name or the shape. A
comment is not the fix.

BAD: the reader has to open three classes to learn what is read and what is saved.

```java
Committed<Prepared> done = database.commit(tx -> {
    RequestGroup group = new RequestGroup(ledger.findRecords(ids), balances.findAll(keys));
    requests.forEach(group::record);
    Prepared prepared = group.prepared();
    writer.apply(tx, prepared);
    return prepared;
});
return done.value().answers();
```

GOOD: the names say it.

```java
Batch saved = database.inTransaction(tx -> {
    List<AccountBalance> accountBalances = balances.findAllForUpdate(tx, accountIds);
    List<Payment> existingPayments = payments.findByIds(paymentIds);

    Batch batch = new Batch(existingPayments, accountBalances);
    for (PaymentRequest request : requests) {
        batch.add(request);
    }

    balances.saveAll(tx, batch.balanceChanges());
    payments.insertAll(tx, batch.newPayments());
    return batch;
});
return saved.answers();
```

## SOLID, as checks

| Principle | Ask | Fault | Fix |
|---|---|---|---|
| Single responsibility | Can you say what the class does without "and"? | more than 5 dependencies, or rules, storage and output together | split by reason to change |
| Open/closed | What do you edit to add one more type? | the same `switch` or `if` chain on a type in two places | strategy or sealed type, chosen once |
| Liskov substitution | Can each implementation stand in for the others? | `UnsupportedOperationException`, an override that does nothing or changes the meaning, `instanceof` at the caller | composition, or separate interfaces |
| Interface segregation | Does each caller use every method it is given? | a method one caller never needs, such as a controller that can see `save` | make it need something that caller lacks, such as an open transaction, or give an interface per caller's need |
| Dependency inversion | Can the rules be tested with no database, network or clock? | `new HttpClient()` inside a rule, field injection | pass it in; put an interface at the outside system, the database included |

Every service and every repository is an interface with one hidden implementation, so a caller depends on what it does
and not on how. Any other interface earns its place in two cases: a second implementation exists, or it separates the
rules from an outside system.

```java
public interface AccountService {                                                // all that a caller sees
    Account find(String id);
    void save(DbTransaction tx, Account account);                                // a controller has no tx to pass
}
@Service class AccountServiceImpl implements AccountService {                    // package-private
    private final AccountRepository accounts;                                    // its only repository
}
```

Enforce these with architecture tests, such as ArchUnit, so that the build fails when:

- a class is outside `<layer>/<entity>`, or in another entity's folder; code that every entity shares is the exception
- a service or repository class is not an `Impl` of its own interface
- a service uses more or less than one repository, or another entity's
- a controller uses a repository or opens a transaction

BAD: the steps of one action are public, and `BankEventService` runs them.

```java
public interface TransferService {
    Transfer findForUpdate(DbTransaction tx, String id);
    void apply(DbTransaction tx, BankEventType type, Transfer transfer);
}
```

GOOD: the action is public. The lock and the state change stay inside, and `BankEventService` only records the event
id.

```java
public interface TransferService {
    void receive(BankEvent event);
}
```

## Example

BAD: one method knows HTTP, the rule, the storage and every fee type.

```java
ResponseEntity<?> pay(PayRequest request) {
    Account account = jdbc.queryForObject(...);
    BigDecimal fee = request.type().equals("WIRE") ? WIRE_FEE : request.type().equals("ACH") ? ZERO : CARD_FEE;
    if (account.getBalance().compareTo(request.amount().add(fee)) < 0) return badRequest().build();
    jdbc.update(...);
}
```

GOOD: each part has one reason to change, and the rule is tested with plain values.

```java
// controller: turns HTTP into a call, and the result into a response
PaymentResponse pay(PayRequest request) { return mapper.toResponse(payments.pay(mapper.toPayment(request))); }

// service: the order of the steps, in one transaction; accounts is AccountService, payments is PaymentRepository
Payment pay(Payment payment) {
    return database.inTransaction(tx -> {
        Account account = accounts.findForUpdate(tx, payment.accountId());
        accounts.save(tx, account.debited(payment.total()));
        return payments.insert(tx, payment);
    });
}

// model: the rule, next to the data it reads
Account debited(Money amount) {
    if (balance.isLessThan(amount)) { throw new InsufficientFundsException(id); }
    return withBalance(balance.minus(amount));
}
```

## After each slice

With the tests green, and before the commit, answer these about the code just written. Fix each "no" now.

1. Does each class have one job and a name that says it?
2. Is each rule in one place, on the type whose data it reads?
3. Do dependencies point inward, can the rules be tested with plain values, and does each service use one repository,
   its own, through its interface?
4. Is each public service method a whole action, with no lock or step that a caller must run in the right order?
5. Would one more type, or the next likely requirement, be an addition and not an edit in several files?
6. Does a requirement need everything here? Remove what none needs.
7. Could the user explain why each class exists?
8. Can someone who has never seen the code say what each method reads, changes and answers, from its names alone?
