# Support tickets (invented for this test) and what the code says

Tickets:
1. "I can see the order but Accept doesn't work, it says only an owner or admin can answer" (PaperCo, user is a Viewer)
2. "Accept is greyed out and it says the order has closed" (closing date passed)
3. "It says this invitation was sent to a different email" (user signed in with personal gmail, order went to work email)
4. "It says the shop withdrew this invitation"

Code facts:
- Roles that may accept or decline: Owner, Admin, Staff. Viewer cannot. A Viewer's role is changed by an Owner
  or Admin under Settings > Members > Edit Role. (403 insufficient_scope from PATCH /v1/supplier/orders/{id};
  the web app shows "Only an owner or admin can answer invitations." That message is wrong: Staff can answer too.)
- Closed: once the order's closing date passes, the public order page shows "This order has closed and no longer takes
  answers." (HTTP 410). Nothing the supplier can do in the product; they contact the shop.
- Different email: the public page warns "This invitation was sent to a different email" and goes on: "Sign out
  and open the link from that inbox, or sign in with the matching account. You can still respond below without
  signing in." So the warning does not block answering on the public page; accepting in the app needs the account
  the order was sent to (or a teammate at that company).
- Withdrawn: "The shop withdrew this invitation." The shop cancelled it; no action in the product.
- Support email: support@example.com
