# Facts for the article (invented for this test)

Screen: a signed-in supplier opens a delivery from **Orders** in the sidebar. A card starts closed; its header reads like
"3 requests to answer · 2 orders · Accept to add a line to your deliveries", with a "Show" button. Opened, it lists
each order with its order lines (components/supplier/deliveries/requests-card.tsx).

- Buttons on each line: "Accept" and "Decline".
- A declined line is counted in a line like "1 declined order request" with a "View" button; it opens
  "Declined requests", where "Accept anyway" accepts it while the order is open.
- Checkbox, once per order above its lines: "Also accept new lines on this order". When ticked, later lines from the same
  shop's order are accepted automatically. It can be turned off later from the delivery's order menu:
  "Stop accepting new lines automatically". Turning it off does not change lines already answered.
- Accepting adds the line to the supplier's deliveries; details and invoicing open only after accept. Declining tells the
  shop; nothing is added.
- Permission: roles Owner, Admin and Staff can accept or decline. Viewer cannot.
  Code: RolePermissions.java grants supplier_orders:respond to owner, admin, staff.
  API: PATCH /v1/supplier/orders/{id}; a Viewer gets 403 insufficient_scope.
- Errors the supplier can see (lib/orders/supplier-order-answers.ts):
  - 410: "This order has closed and no longer takes answers."
  - "The shop withdrew this invitation."
  - 404: "This invitation is no longer available."
- A company cannot be the supplier on its own order (accept refused, decline allowed).
- Support email: support@example.com
