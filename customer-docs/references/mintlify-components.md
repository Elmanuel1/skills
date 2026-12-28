# Mintlify components in help articles

Every article uses the same few Mintlify components the same way, so readers learn the layout once. The components
come from Mintlify's component library ([components](https://www.mintlify.com/docs/components/tooltips)); the shared
ones live in `help-center/snippets/` in the web app's repo.

## Quickstart

```mdx
---
title: "Send an order request for an order line"
description: "Ask your suppliers to price one order line, and see who answered."
keywords: ["order request", "purchase order", "order line", "wholesaler", "supplier", "price"]
icon: "paper-plane"
boost: 2
---

import { OrderRequest, OrderLine, Supplier } from "/snippets/terms.mdx";
import StillStuck from "/snippets/still-stuck.mdx";

Send an <OrderRequest>order request</OrderRequest> to ask your <Supplier>suppliers</Supplier> to price one <OrderLine>order line</OrderLine>,
one item in the order like printer paper or pens.

<Steps>
  <Step title="Open the order line">
    In the order, open **Order lines** and find the line.
  </Step>
  <Step title="Send the request">
    Select **Send request**, choose the suppliers, then select **Send request**.
  </Step>
</Steps>

<Note>Suppliers can read and decline an order request without an account.</Note>

Next: [Track who opened, declined or priced](/for-shops/track-order-responses)

<StillStuck />
```

## Term tooltips

A term tooltip is a product word with a dotted underline that shows its definition on hover or tap, with a link
to its glossary entry.

- `snippets/terms.mdx` exports one component per glossary term (`Order`, `OrderLine`, `OrderRequest`, `Supplier`, ...).
  Each wraps Mintlify's `<Tooltip>` with the term as `headline`, the definition as `tip`, "Open the glossary" as
  `cta` and the glossary anchor as `href`.
- The `tip` is word for word the first sentence of that term's entry in `help-center/glossary.mdx`. Change both
  together; CI (`check_terms.py`) fails the PR when they differ.
- Wrap only the first use of a term in an article. The children are the words as the sentence needs them
  (`<Supplier>suppliers</Supplier>`).
- When the task needs the meaning, say it in the sentence too. The tooltip is extra help, not the only place a
  definition lives.
- A new term gets a glossary heading, a component in `terms.mdx` and a row in `check_terms.py`'s list in one PR.

## Steps

A how-to's numbered task is a `<Steps>` block: one `<Step>` per action, seven or fewer, its `title` the action in a
few words and its body the full sentence with the bold labels. The rules in SKILL.md's Steps section still apply
inside each step. A short list that is not a task (things to check, options) stays a plain list.

## Callouts

| Component | For | Example |
|---|---|---|
| `<Note>` | A fact the reader should not miss but can act without | "Suppliers can read an order request without an account." |
| `<Warning>` | Something that cannot be undone or costs money | "Cancelled is final: the order can't be reopened." |
| `<Tip>` | A faster or better way | "Import a spreadsheet to add many suppliers at once." |
| `<Info>` | Who can do this, or what you need first | "Owner, Admin or Staff can send order requests." |

At most two callouts on a page; a page full of boxes has no emphasis left.

## The ending

Every article ends with `<StillStuck />` from `snippets/still-stuck.mdx`, which renders "Still stuck? Email
support@example.com". The check script accepts the component or the written line.

## Icons and boost

- `icon` in the front matter: one Font Awesome name that pictures the task (`file-import`, `paper-plane`,
  `scale-balanced`), so the sidebar is easy to scan. Pages in one group use different icons.
- `boost: 2` on the three most requested pages of a category, so the help center's own search ranks them first.
