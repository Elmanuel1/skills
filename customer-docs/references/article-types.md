# Article types

One template per type. Each part is in the order readers need it; a part with nothing to say is left out, not
filled. The structure follows the DITA 1.3 task, concept, reference and troubleshooting topics, and the help-article
templates of Help Scout, Zendesk and Mailchimp ([sources.md](sources.md)).

## How-to

```markdown
# <Verb> <object>, in the reader's words           e.g. Accept or decline an order

<One or two sentences: what this does for them and the answer to the obvious question.>

<Optional> **Before you start:** <what they need: an account, a role, a file>.

1. <Place first, then action: Under **Order requests**, select **Accept**.>
2. <...seven steps or fewer...>
3. <The saving step: Select **Send invoice**.>

<What they see when it worked.>

## <A question they will have, as a heading>          e.g. Who can accept an order

<The answer.>

## If something goes wrong                            (only when there are known errors)

- **"<exact error text>"** <Why, in plain words.> <What to do.>

Next: [<the task that usually follows>](link)

Still stuck? Email support@example.com
```

Example opening, for a supplier:

> # Accept or decline an order
>
> Accepting an order adds it to your deliveries so you can see the details and send an invoice. Declining tells the shop
> you won't fill it; you can still change your mind while the order is open.

## Troubleshooting

```markdown
# <The symptom, as the reader would describe it>     e.g. "Accept" is greyed out on an order

<One sentence: what is going on, in the reader's words.>

## <Cause 1, as a plain statement>                    e.g. Your role can't answer orders

<How to tell this is the cause.>

1. <Fix step.>
2. <Fix step.>

## <Cause 2>

...

Still stuck? Email support@example.com with the order's number and a screenshot.
```

Order causes from most to least common. A cause with no fix the reader can apply says who can fix it ("Ask the
shop to resend the order").

## Concept

```markdown
# What is <term> / How <thing> works               e.g. How product imports are counted

<One plain sentence: what it is.>

<Why it matters to them: what it changes about what they do or pay.>

## <A question, as a heading>

<The answer, with one worked example using demo names and real numbers from the code or plans API.>

Related: [<task article>](link) · [<task article>](link)
```

A concept article explains; it holds no steps. Link to the how-to that uses it.

## Reference

```markdown
# <The things, plural>                              e.g. Roles and what each can do

<One sentence: what the table is for.>

| <Thing> | <What it means / what it allows> |
|---|---|
| **Owner** | ... |

<Notes the table can't hold, as short bullets.>
```

The row labels are the exact words on screen. Keep tables to the columns a reader compares; a long cell is a
sign it belongs in a concept article.

## Glossary entry

```markdown
## <Term>

<One sentence a newcomer understands, without another product term in it.> <Optional: one example.>

See: [<the article where it is used>](link)
```

Example:

> ## Order line
>
> One item in an order that a shop wants to buy, such as printer paper or pens. A supplier accepts or
> declines each line on its own.

## Questions people ask

There is no FAQ page. A question that keeps coming up is a heading in its topic's article, worded as the reader asks
it ("Can I decline without an account?"), with the answer in the first sentence under it. If a question has no
topic article, it needs one.
