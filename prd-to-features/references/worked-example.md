# Worked example — for the Customer Returns PRD

Inputs:

- PRD: [PRD] Customer Returns Portal (Confluence page <page-id>)
- Initiative: customer-returns
- decisions.md, dependencies.md from the grill-me session

Affected repos (auto-detected from decisions.md + dependencies row sources):

- `shop-web` on `dev` — customer returns portal UI + staff-side returns
  list (the scope expansion from row #13)
- `shop-api` on `main` — Java API for customer sign-in, returns, questions,
  return updates
- `shop-migrations` on `main` — customers table migration

Source audit highlights:

- `shop-web/components/orders/order-detail.tsx` exists, has several
  tabs, **zero return/customer/Resend references** → the PRD's "no new UI
  work required" claim is FALSE → new Story required for staff-side
  surface.
- `shop-api/temporal/` directory exists → the PRD's "log on failure"
  notification model has a better alternative → Story 9 below.
- `shop-api/blocked_addresses.txt` exists but is for a
  different policy goal than return-address checking → adopt a maintained
  library that covers both classifications.
- `shop-api/config/rate-limits.yml` confirms per-instance rate limiting → Story
  10 below moves it to the API gateway.

Stories the skill would propose (all sized from source-level file
inventory, not PRD text):

1. **Customers table foundation migration** (`shop-migrations`) — adds
   `email_normalized` + `email_hash`, ships first. ~3 file changes. 1 day.
2. **Return-address check library integration** (`shop-api`) — adopt
   the chosen library, wire into the return request. ~5 file changes. 1 day.
3. **Customer sign-in flow** (`shop-api` + `shop-web`) —
   look-up by email, sign-in link, set-password page,
   sign-in page, hard-sign-out UX. ~12 file changes. 3 days.
4. **Customer returns dashboard + detail page** (`shop-web`) —
   list, detail, keep-or-return controls. ~10 file changes. 2 days.
5. **Return label download with redownload affordance** (`shop-api` +
   `shop-web`) — pre-signed URL endpoint, list UI. ~6 file
   changes. 1 day.
6. **Return question + reply flow** (`shop-api` + `shop-web`) —
   submit, list, staff reply, in-app + email notifications. ~10 file
   changes. 2 days.
7. **Guest customer auto-provisioning** (`shop-api`) — email look-up,
   create-or-join, race resolution. ~8 file changes. 2 days.
8. **Staff-side returns list inside Order detail**
   (`shop-web`) — the scope expansion from falsified row #13.
   New tab/section, decision status column, Resend button (state-aware),
   Q&A modal. ~14 file changes. 4 days.
9. **Return update fan-out via workflow** (`shop-api`) — replaces the
   PRD's "log on failure" model per row #15 missed-reuse resolution. ~6
   file changes. 1 day.
10. **Rate limit moves from each instance to the API gateway for the returns API** (`shop-api` +
    infra) — order look-up + general customer limits. ~4 file changes,
    plus gateway rules. 1 day.

Each Story file lands at the corresponding repo's
`.specs/features/NN_<slug>.md`. One Epic in the SHOP Jira project, 10
Stories linked to it, ~30 Tasks under those Stories.

Stories 8, 9, and 10 didn't exist in the PRD body — they came from
falsified / missed-reuse ledger rows surfaced during the original
grill-me session. That's the value of requiring grill-me artifacts as
input AND of source-grounded sizing.
