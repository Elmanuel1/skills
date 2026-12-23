# Let the compiler refuse it

Two mistakes that a comment only warns about: a move that is illegal from the current state, and a write outside a
transaction. Give each a type, as Rust code does, and the wrong call does not compile. The examples are Java.

## One type per state

Use this when a record has states and some moves are illegal. A status that is only shown can stay an enum.

BAD: every move exists on every transfer, and each one has to remember to check.

```java
Transfer reject() {
    if (status != PENDING) { throw new NotApplicableException(id, status); }
    return withStatus(REJECTED);
}
```

GOOD: a state has only its legal moves, and each move names the state it leads to.

```java
sealed interface Transfer {
    record Pending(String id, Order order) implements Transfer {
        Settled settle() { return new Settled(id, order); }
        Rejected reject() { return new Rejected(id, order); }
    }
    record Settled(String id, Order order) implements Transfer {
        Returned giveBack() { return new Returned(id, order); }
    }
    record Rejected(String id, Order order) implements Transfer {}   // no moves: the end
    record Returned(String id, Order order) implements Transfer {}

    default Transfer apply(EventType event) {
        return switch (this) {
            case Pending pending -> switch (event) {
                case SETTLED -> pending.settle();
                case REJECTED -> pending.reject();
                case RETURNED -> throw notApplicable(event);
            };
            ...
        };
    }
}
```

- The stored state and the event are known only at run time, so one `switch`, `apply`, still refuses a bad pair. Give
  it no `default`: a new state or event then does not compile until it is handled.
- A flag that changes what is legal, such as "return received", is a state of its own, not a boolean next to the
  status.
- The database keeps a status column. One function turns a row back into its state.
- Test every state against every event.

## A transaction you must hold

Every method that locks or writes takes a `DbTransaction`. Only `Database` can create one, inside a block.

```java
public final class DbTransaction { DbTransaction() {} }   // package-private constructor

public <T> T inTransaction(Function<DbTransaction, T> work) {   // on Database, in the same package
    return transactions.execute(status -> work.apply(new DbTransaction()));
}

return database.inTransaction(tx -> {   // all of this is saved, or none of it
    Account account = accounts.findForUpdate(tx, order.accountId());
    ...
});
```

- Repository methods take it too, not only services. An architecture test checks it for every `insert`, `update`,
  `delete` and `ForUpdate` method, and keeps other code from opening transactions. The exception is a single insert
  with nothing to save next to it, such as a quote: one statement needs no block. Name that method in the test.
- `tx` proves that a transaction is open; it does not carry the connection. The repositories must use the same
  `DataSource` as the transaction manager, through `JdbcClient` or `JdbcTemplate`, so that their writes join it.
- Never store `tx` in a field. Rust refuses to use it after the block ends; Java does not.

In a language with no sealed types or private constructors, keep the check inside the move and test each illegal pair.
