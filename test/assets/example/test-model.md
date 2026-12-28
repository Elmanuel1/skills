# Test model: Order totals (example)

The test model for `requirements.md`. Each condition cites a requirement ID and states only when it applies.

## Models

| Model | Risk | Covers |
|---|---|---|
| pricing | money | line prices, discount and the order total at submit |
| listing | none | the customer's order list: sorting, paging and filters |

## Parameters

| Model | Parameter | Role | Values |
|---|---|---|---|
| pricing | quantity | input | present, absent |
| pricing | price | input | positive, zero, ~negative |
| pricing | discount | input | none, percent, amount |
| pricing | count | input | 1, 1000, ~1001 |
| pricing | currency | data | CAD, USD |
| pricing | rounding | data | exact, half-cent |
| pricing | tax | data | none, gst, hst, qst |
| pricing | revision | data | first, resubmit |
| pricing | files | data | none, attached |
| listing | sort | data | newest, oldest, total |
| listing | page | input | first, middle, last, ~beyond-last |
| listing | size | data | 1, 20, 21, 100 |
| listing | status | data | draft, submitted, accepted, rejected |
| listing | search | data | none, name, number |
| listing | role | data | owner, member |
| listing | locale | data | en, fr |

## Constraints

| Model | Rule |
|---|---|
| pricing | if discount = none then rounding = exact |

## Conditions

| ID | Model | Kind | When | Expect |
|---|---|---|---|---|
| OT-6 | pricing | outcome | price = negative | `400` `api.order.negativePrice`, nothing stored |
| OT-7 | pricing | outcome | count = 1001 | `400` `api.order.tooManyLines`, nothing stored |
| OT-3 | pricing | outcome | price != negative and count != 1001 and discount = percent | total is the line sum minus the percent, half-up to the cent |
| OT-4 | pricing | outcome | price != negative and count != 1001 and discount = amount | total is the line sum minus the amount |
| OT-5 | pricing | outcome | price != negative and count != 1001 and discount = none | total is the line sum |
| OT-1 | pricing | check | quantity = present and price != negative and count != 1001 | |
| OT-2 | pricing | check | quantity = absent and price != negative and count != 1001 | |
| OT-8 | pricing | check | price = zero and count != 1001 | |
| OT-7 | pricing | check | count = 1000 and price != negative | |
| OT-10 | listing | outcome | page != beyond-last | the page's orders in the chosen order |
| OT-11 | listing | outcome | page = beyond-last | an empty page with the total count |
| OT-12 | listing | check | page = first | |
| OT-13 | listing | check | page = last | |

## Own cases

| ID | Case |
|---|---|
| OT-9 | a refused submit logs one `INFO` line with its error code and no line contents |
