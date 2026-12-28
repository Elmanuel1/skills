## Auto-accept (engineering notes)

Auto-accept is a per-order opt-in held on the company's supplier order member row
(`supplier_order_members.auto_accept_lines`, default `false`). At send, `OrderRequestInsertService` reads the
order's members once and `SupplierAutoAcceptService.applyAutoAccept` records a request as accepted
(`answer` = `confirmed`, `supplier_company_id` set, `confirmed_at` stamped, no responder) when it has the same
account key as a member whose company is set and has auto-accept on. The account key is the lower-cased email address,
or the phone number for a guest. Every other request stays `pending`. The usual order email goes out
either way.

Turned on by accepting with `autoAcceptLines: true` (`PATCH /v1/supplier/orders/{id}`) or on/off with
`PATCH /v1/supplier/deliveries/{id}/members/{orderId}` (`supplier_orders:respond`, 204). Turning it off leaves earlier
answers as they are, and turning it on leaves lines already pending as `pending`. It covers one order only.

UI: checkbox "Also accept new lines on this order" next to Accept; order menu items "Accept new lines
automatically" / "Stop accepting new lines automatically". Roles: Owner, Admin, Staff.
Support email: support@example.com
