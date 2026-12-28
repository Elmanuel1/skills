# Requirements: Order totals (example)

EARS form. IDs are stable; tests cite them. `test-model.md` states when each one applies.

- **OT-1** When a line has a quantity and a unit price, the order shall price the line as quantity times unit price.
- **OT-2** When a line has a unit price and no quantity, the order shall price the line as 0 and show it as rate only.
- **OT-3** Where a discount percent is set, the order total shall be the line sum minus that percent, rounded half-up to the cent.
- **OT-4** Where a discount amount is set, the order total shall be the line sum minus that amount.
- **OT-5** Where no discount is set, the order total shall be the line sum.
- **OT-6** If a unit price is below 0, the API shall answer `400` `api.order.negativePrice` and store nothing.
- **OT-7** If an order has more than 1,000 lines at submit, the API shall answer `400` `api.order.tooManyLines` and store nothing.
- **OT-8** When a unit price is 0, the order shall show the line as included at no charge.
- **OT-9** The API shall log each refused submit at `INFO` with its error code.
- **OT-10** When the customer's order list is read, the API shall return the requested page in the chosen order.
- **OT-11** If the requested page is past the last page, the API shall return an empty page with the total count.
- **OT-12** When the first page is read, the API shall return no previous-page link.
- **OT-13** When the last page is read, the API shall return the remaining orders and no next-page link.
