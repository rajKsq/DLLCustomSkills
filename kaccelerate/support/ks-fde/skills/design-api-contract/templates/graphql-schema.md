---
template: graphql-schema
type: contract
title: GraphQL schema (SDL) with a traced operation index
best_for: a UI that composes many entities on one screen, or a backend-for-frontend, when the spine chose GraphQL
format: GraphQL SDL specs/contracts/<service>.graphql, plus a traced index specs/contracts/<service>.graphql.md
recommended: false
---
# GraphQL schema

Only when the decision spine (or an ADR) chose GraphQL; otherwise raise it as a decision first.

**Trace:** SDL has no extension keys, so each query, mutation and subscription field carries a description line
`trace: API-<fieldName>` and the index file below (front-matter `id: API-<service>Graph`, `type: api`,
`derived_from` the DM entities and REQs) is what ks-trace validates, versions and checks for drift.

## `<service>.graphql`
- Types named after DM entities; field names camelCase; non-null (`!`) mirrors the DM's required column.
- `Query`: reads, with cursor pagination (`first`, `after`, a `…Connection` type) per the spine.
- `Mutation`: one per business action, verb first (`submitClaim`), input type `<Action>Input`, a payload type
  with the result and `userErrors { field message code }` for business-rule failures (the 422 equivalent).
- `Subscription`: only where a screen needs push updates.
- Scalars: `DateTime`, `Date`, `Money` per the spine's conventions.
- Authorisation: a directive (`@auth(roles: [...])`) or a resolver rule per field, from the spine.

## `<service>.graphql.md` (index)

| Field | Kind | REQ | DM | Auth | Business errors |
|---|---|---|---|---|---|

Plus: depth and complexity limits, persisted queries or not, deprecation policy (`@deprecated(reason:)`, never
remove a field without a proposal).

## Mocks
One example response per query and mutation in the index, synthetic; the UI builds against them.

---
Worked fragment (invented):

```graphql
type Mutation {
  "trace: API-confirmBooking"
  confirmBooking(input: ConfirmBookingInput!): ConfirmBookingPayload!
}
type ConfirmBookingPayload {
  booking: Booking
  userErrors: [UserError!]!   # code SLOT_TAKEN when the slot was booked meanwhile (REQ-012)
}
```
