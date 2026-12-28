---
name: customer-docs
description: Write and review customer-facing help articles for the product's help center (example.com/help) in plain language for non-technical readers, shop owners, suppliers, company admins and the people who pay. Picks the article type (how-to, troubleshooting, concept, reference, glossary), follows its template, takes every fact, button label and error message from the code, and runs a check script for sentence length, reading grade, leaked internal terms and banned words. Use whenever someone asks to write, draft, edit, review or plan a help article, help center page, user guide, how-to, FAQ, troubleshooting page, onboarding guide or glossary for customers, or to turn engineering notes, a spec or a PR into customer docs, even if they only say "document this feature for users". Not for engineering READMEs, API references or runbooks (tech-writing-style) or for UI copy inside the app.
metadata:
  version: "1.2.0"
---

# Customer docs

Help articles for people who run a shop for a living, not people who build software. A reader is a shop owner
between customers, an office manager on a phone, or a supplier's salesperson who just got an order email and has never
heard of the product. They skim, they skip to the steps, and they leave the moment the page stops answering their
question. Every rule below serves that reader.

This skill sits beside `no-em-dashes` (it applies here too) and replaces `tech-writing-style` for customer text:
that skill is for engineers and asks for code, file paths and citations, which customers must never see.

## Quickstart

1. Name the reader, their task and where they are (ISO 24495-1, principle 1): "Maria, a supplier, on her phone, just
   got an order email, wants to know if she must sign up to say no."
2. Pick the article type from the table below and copy its template from
   [references/article-types.md](references/article-types.md).
3. Collect the facts from the code, not from memory or the spec (see Facts come from the code).
4. Write the article.
5. Run the check script and fix every finding, where `<skills>` is the folder these skills are installed in, such as
   `~/.claude/skills`:

   ```bash
   python3 -I <skills>/customer-docs/scripts/check_article.py article.md
   ```

6. Read it once as the reader in step 1. If they would have to ask a question, answer it in the article.

## Where articles go

The help center is Mintlify at `help.example.com`, built from `<web app>/help-center/`, where `<web app>` is the web app's repo:

- One `.mdx` file per article in its category folder (`help-center/for-suppliers/respond-to-an-order.mdx`), with front
  matter `title` (the task or symptom), `description` (one sentence; Mintlify puts it in `llms.txt` and search),
  `keywords` (the trade's own words), `icon` (one Font Awesome name for the sidebar) and, on the three most
  requested pages of a category, `boost: 2`.
- Add the page to its group in `help-center/docs.json`, in order: most requested first.
- Use Mintlify's components the same way on every page: term tooltips, `<Steps>`, callouts and the `<StillStuck />`
  ending ([references/mintlify-components.md](references/mintlify-components.md)). Screenshots go in
  `help-center/images/` and are taken by `yarn help:screenshots`.
- Mintlify makes `llms.txt`, `llms-full.txt`, the `.md` version of the page and the MCP entry on its own: write
  nothing for them.
- Preview with `mint dev` and check links with `mint broken-links` before the PR; CI runs both checks.

## Pick the article type

One article answers one question or one task. A second task is a second article, linked.

| The reader wants to | Type | Title pattern | Example |
|---|---|---|---|
| Do something | How-to | Verb first, their words | Send an order to your suppliers |
| Fix something that went wrong | Troubleshooting | The symptom, as they would say it | "Accept" is greyed out on an order |
| Understand something | Concept | "What is …" or "How … works" | How product imports are counted |
| Look something up | Reference | The thing, plural | Roles and what each can do |
| Know what a word means | Glossary entry | The term | Order line |

There is no FAQ article. A frequent question is a sign the answer belongs in the topic's article, under a heading
worded as the question (GDS, "FAQs: why we don't have them").

## Write for the reader

**Lead with the answer.** The first sentence says what the article helps them do or what the answer is. Readers scan
the top and the left edge (NN/g, F-pattern), so context goes after the answer, never before it.

**Plain words, short sentences.** Aim for a reading age of 9 to 12 (grade 8 or lower), even for experts: GOV.UK writes
for age 9 "even if you are writing for a specialist audience", and WCAG 3.1.5 sets lower secondary level. Keep
sentences to 25 words or fewer, averaging about 20 (GOV.UK, WCAG G153, US Federal Plain Language Guidelines). The
script measures both; treat the grade as a smoke alarm, not a target, since formulas miss unfamiliar short words.

**Talk to them.** "You", active voice, present tense: "You can decline without an account", not "Invitations may be
declined by unregistered users".

**Their words, not ours.** Use the words on the screen and the words of the trade. Never an internal name, table,
field, permission string, status code or code path. A reader cannot act on `supplier_orders:respond` or "403".

| Internal | In an article |
|---|---|
| 403 `insufficient_scope` on `PATCH /v1/supplier/orders/{id}` | Your role can't answer orders. Ask an Owner or Admin to change it. |
| `supplier_orders.viewed_at` is set | The shop sees that you opened it. |
| 410 Gone | "This order has closed and no longer takes answers." |
| ingestion, run | product import |
| SKU | item number (say "stock keeping unit (SKU)" once if the reader will meet "SKU" in the app) |

**Define a product term in the first sentence that uses it**, not a paragraph later. Wrap that first use in the
term's tooltip from `help-center/snippets/terms.mdx`: the reader sees a dotted underline, the definition on hover or
tap, and a link to the term's glossary entry. "Send an `<OrderRequest>order request</OrderRequest>` for one `<OrderLine>order
line</OrderLine>`." When the reader needs the term to finish the task (an order line in "Send an order request"), also
say it in the sentence, because a phone reader may never open the tooltip (NN/g: a tooltip must not hold what the
task needs). A title may use the term before it is defined; the first body sentence then defines it.

**No promises about ease.** Never "simple", "easy", "just", "quick", "simply" or "obviously": what is easy for us is
not easy for someone new (Google inclusive documentation). No marketing words ("powerful", "seamless").

**Readers outside your head.** No idioms, sports or cultural references; spell out the month ("March 4, 2027"); money
with its currency ("CA$25"). Many readers speak English as a second language.

## Steps

Steps are where most readers start, so they carry the most rules (Microsoft Writing Style Guide, Google developer
style guide, DITA 1.3 task):

- Number them. Seven or fewer; split a longer task into two articles or two headed parts.
- One action per step, as a full imperative sentence. Combine actions in the same place: "Under **Order requests**,
  select **Accept**."
- Condition and place first, then the action: "To bill from your own PDF, select **Upload your invoice document**."
- **Bold** every button, menu, tab and field name, exactly as the screen spells it, capitals included. Separate a
  path with ">": **Settings** > **Members**.
- "Select", not "click": readers use touch and keyboards too. "Type" or "enter" for text.
- A button with only an icon is named by what the reader sees, then its label for screen readers: "select the
  three dots (**More actions**)".
- End with the step that saves (**Send invoice**, **Save**), then one sentence on what they see when it worked.
- An optional step starts with "Optional:".

## Troubleshooting

Start with the symptom in the reader's words, then each cause with its fix, most common first (DITA 1.3
troubleshooting: condition, then cause and remedy pairs). Quote an error message exactly, in quotation marks, so
search finds it. For each: what they see, why it happens in plain words, what to do. End with "Still stuck?" and the
support email.

## Facts come from the code

A help article is a promise about how the product behaves. A wrong one costs a support ticket and the reader's trust,
so every fact is checked against the code before it is written:

| Fact | Where it is true |
|---|---|
| Button, tab, status and error wording | The web app: the component or `lib/` helper that renders it (`grep -rn "Accept anyway"`) |
| Who may do what | The permission registry in the backend and the role table in the web app |
| Limits (file size, counts, daily caps) | the web app's rule file and the API's config or OpenAPI spec; when they disagree, the one the reader hits first (the stricter), and tell the engineer |
| Prices and plan limits | never typed into an article: explain how imports and pages are counted in words, and link to the pricing page for the numbers |
| Whether a feature is live | the feature flag in both repos; a hidden feature gets no article |

When code and spec disagree, the code wins and the disagreement goes to the engineer as a follow-up. Never document
legacy pages the navigation no longer links to.

## Say what it does, never how

The help center is public, so a competitor reads it too. An article tells the reader what the product does for them
and what to do next; it never tells them how the product does it.

- **Describe the result, not the method.** "The product reads the catalog and suggests categories", not how it
  reads them. This holds for every feature that does the work for the reader: the product import, "The catalogs
  disagree", product matches ("Good match", "Maybe") and matching the lines of an uploaded invoice. No model,
  vendor, AI technique, scoring, ranking or order of internal steps.
- **No number that reveals a threshold.** Leave out match scores, confidence levels, the cut-off between two
  labels, how many lines or categories the import makes, and any limit the reader cannot hit or change. A number
  goes in only when the reader needs it to act (a file size limit, a daily cap, a closing date), and it comes from
  the code like any other fact.

When the reader asks "why did it do that?", answer with what they can do about it ("Check the category, then select
**Move here**"), not with the logic behind it.

## Screenshots

Help centers use screenshots, but only where they earn their place: the written steps carry the task, and a picture
shows where something is (Mixpanel, Avaya, Splunk and Google style guides). Text in an image cannot be searched,
translated or read aloud, so a screenshot never replaces a step.

- Add one where a step is hard to find on screen: a dense page, a control that is easy to miss, a menu behind an
  icon. Skip it when the step names a button the reader can already see.
- One GIF in place of three or more screenshots in a row, beside the written steps, with no flashing (Mozilla,
  Splunk). Anything longer than about 20 seconds, or that needs narration, is a video.
- Crop to the part that matters; demo companies only, no real customer data.
- Annotate the same way everywhere: one highlight colour and numbered markers that match the step numbers.
- Alt text says what the image shows in under 155 characters, without "Image of".
- Every step still reads on its own without the picture: screen readers, slow phones and stale screenshots.
- Name each screenshot the article uses so `yarn help:screenshots` can retake it on stage; retake them when a
  screen changes and before each release.

## Links and headings

- Link text says where it goes: "see Roles and what each can do", never "click here" or "read more" (WCAG 2.4.4).
- Link only to an article that exists, by its real address. When the article you need is not written yet, write
  `[TODO: link to <title>]` so the gap is visible; never a `#` or a guessed address, which ships a dead link. The
  check script lists every TODO so none is published.
- A heading names what its section answers: "Who can accept an order", not "Permissions" (WCAG 2.4.6).
- End a how-to with one "Next:" link to the task that usually follows.

## Before you hand it over

1. `python3 -I <skills>/customer-docs/scripts/check_article.py <file>` reports no findings, or each one left has a reason you can state.
2. The title is the reader's task or symptom, in their words.
3. The first sentence answers the question.
4. Every fact was checked in the code; list the files you read when you hand the draft over.
5. Every UI label is bold and matches the screen exactly.
6. No internal term, code, path or status code is left.
7. It says what each feature does, never how, and no number in it reveals a threshold.
8. Every product term is defined or wrapped in its tooltip on first use.
9. Steps use `<Steps>`, warnings and tips use callouts, as in references/mintlify-components.md.
10. It ends with `<StillStuck />` ("Still stuck? Email support@example.com").

## References

- [references/article-types.md](references/article-types.md): the template for each article type, with an
  example of each.
- [references/sources.md](references/sources.md): the standards and style guides behind each rule, with links and how
  each was read.
- [references/mintlify-components.md](references/mintlify-components.md): term tooltips, `<Steps>`, callouts, the
  `<StillStuck />` ending, icons and boost, with the snippet files they come from.
- [references/judging-articles.md](references/judging-articles.md): how to review an article, or grade one with a
  model as judge: one check per call, the facts and the code as reference, PASS, FAIL or UNKNOWN, and how to
  validate the judge against a person. Read it when asked to review a draft or to write evals for this skill.
- `scripts/check_article.py`: the mechanical checks. Run with `--help` for the list.
