---
name: pm-brief
description: 'Write a feature, design or status message for a product manager or other non-engineer. Use when the user asks to explain something "to a PM", "simply", "for product", "for the team", "in plain English", or to summarise a spec, flow or plan for someone who decides scope rather than code. Turns a technical design into a short brief: one-line summary, a story with named people, numbered user steps, rules, first-release vs later, and the decisions and risks that need them.'
---

# PM Brief

A brief for a product manager answers four questions fast: what is it, how does a user go through it, what's in the first release, and what do you need from me. Everything else is left out.

Pair with the `no-em-dashes` skill.

## The shape

1. **Title:** the feature's user-facing name, not the code name ("Supplier-sent offers", not "supplier-invite" or "offer_invitations").
2. **What it is:** one sentence, the user's benefit. No background, no history.
3. **The flow:** numbered steps in the order the user lives them. Each step starts with a bold verb phrase ("**Supplier sends.**") and is one or two sentences.
4. **Rules:** one line each. Give the reason only where it isn't obvious ("so the feature can't be used for spam").
5. **First release vs later:** a two-column table. Scope is the PM's main question.
6. **Decision needed:** the open question, its options in plain words, and what waits on it.
7. **Risk:** what could go wrong, in business terms ("would also stop order emails"), and what limits it.

Drop a section that has nothing in it. Never add one for engineering detail.

## Rules

- **One running example with real-looking names:** a supplier (Acme Paper), a shop (ShopCo), a person (Ann). Use the same names all the way through.
- **The user's words, not the system's.** No endpoints, status codes, table or column names, enum values, permission strings, class names, requirement IDs or PR numbers. Translate them:
  - `orders:create`: "permission to create orders"
  - `404` / `400`: "can't be sent", "isn't allowed"
  - `order_invitations` / `confirmed`: "the invitation", "accepted"
- **Leave out what a PM doesn't decide:** transactions, locks, retries, idempotency, mappers, migrations, caches, indexes. Keep only their effect on users ("sending twice doesn't send two emails").
- **Statuses and lists are complete.** If the user sees states, list every one (Sent, Viewed, Bounced, Accepted, Declined, Cancelled). A partial list reads as the full list.
- **Short sentences, plain verbs.** "Ann picks one", not "the receiver selects a target order".
- **No hedging, no marketing.** No "simply", "seamlessly", "robust", "should be able to".
- **End on what needs them.** If nothing does, say so in one line.

## Before sending

- Read it as someone who has never seen the code. Any word they would have to ask about gets replaced.
- Check every user-visible state, rule and limit against the spec: the brief may leave detail out, but must not contradict it.
- If writing the brief exposes a gap in the design (a state the user never hears about, a notification missing), point it out to the user separately. Don't paper over it in the brief.

## Example

The brief below was written from `.specs/supplier-invite` (requirements, decisions, ADRs).

```markdown
**Supplier-sent offers: how it works**

**What it is:** a supplier can send an offer to a shop without waiting to be invited. The shop doesn't need to be on our site yet.

**The flow**
1. **Supplier sends.** Acme Paper enters the shop's work email, the product name, the closing date and its offer. The shop gets an email with a link.
2. **Supplier tracks it.** Acme sees each offer as Sent, Viewed, Bounced, Accepted, Declined or Cancelled. Viewed means the shop actually opened the offer page. Acme also gets an email when the shop accepts or declines.
3. **Shop opens the link.** Ann at ShopCo sees the offer. She can decline right there without an account. To accept, she signs in or signs up.
4. **Shop picks where it goes.** Our site suggests which of ShopCo's open orders the offer probably belongs to. Ann picks one, searches, or starts a new order, then picks or creates the order line.
5. **Accepted.** The offer lands in that order like any normal offer. Acme now sees the order in its Orders list and can chat with ShopCo, and from here it's the usual order process.

**Rules**
- Anyone at ShopCo with permission to create orders can accept, not only Ann.
- Offers to personal emails (gmail and the like) can't be sent; a work email is needed.
- Each supplier can send 10 new offers a day, so the feature can't be used for spam.
- Until accepted, the supplier can revise or cancel. After a decline, the shop can still change their mind and accept.
- No reminder emails.

**First release vs later**

| First release | Later |
|---|---|
| Emails to the shop and back to the supplier | In-app notifications for both sides |
| Supplier sees every status | Unsubscribe options, then turn it on in production |
| Order suggestions, accept, decline, cancel | |

**Decision needed from product:** what the unsubscribe link in these emails should block. Options: all supplier offers to that person, or only offers from that one supplier. The feature stays off in production until this is decided.

**Risk:** if suppliers send unwanted offers and recipients mark them as spam, our email provider could suspend our account, and that would also stop order emails. The daily cap limits this, and we'll watch spam complaints once it's live.
```

Why it reads easily:
- the first line says what it is;
- one story (Acme, ShopCo, Ann) carries the whole flow;
- the steps follow the user, not the system;
- scope is a table;
- it ends on the one decision and the one risk the PM owns.
