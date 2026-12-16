---
template: async-events-asyncapi
type: contract
title: AsyncAPI 3.0 event contract
best_for: event-driven integration - a service publishing or consuming messages on a broker (Kafka, RabbitMQ, a cloud bus, webhooks)
format: YAML specs/contracts/<service>.asyncapi.yaml, plus a traced index specs/contracts/<service>.events.md
recommended: false
---
# AsyncAPI event contract

For the events a service owns (publishes) and the ones it consumes. Requests a user waits on stay in OpenAPI;
a service can have both files.

**Trace:** every AsyncAPI operation carries `x-trace: API-<operationId>` and `x-derived-from`, as in OpenAPI.
ks-trace reads OpenAPI `paths` only, so also write the index file below (front-matter `id: API-<service>Events`,
`type: api`, `derived_from` the DM entities and REQs): it is what validate, drift and impact see.

## `<service>.asyncapi.yaml`
- `asyncapi: 3.0.0`; `info` (title, version, the owning container); `defaultContentType`; `x-template`.
- `servers`: broker protocol and placeholder host.
- `channels`: one per topic or queue; address naming per the spine (`<domain>.<entity>.<event>.v1`).
- `operations`: `action: send | receive`, `channel`, `operationId` (camelCase, past-tense event for send:
  `claimSubmitted`), `x-trace`, `x-derived-from`.
- `components.messages`: payload schema named after the DM entity + event; headers carry `eventId`, `occurredAt`,
  `correlationId`, `schemaVersion`.
- Examples: ≥1 synthetic payload per message.

## Rules the index records
- **Ordering and keys:** the partition or ordering key per channel.
- **Delivery:** at-least-once by default; consumers are idempotent on `eventId`.
- **Retries and dead letters:** per consumer.
- **Versioning:** a breaking payload change is a new channel version (`.v2`), both published during migration.

## `<service>.events.md` (index)

| operationId | Action | Channel | Message | REQ | DM | Consumers |
|---|---|---|---|---|---|---|

---
Worked fragment (invented):

```yaml
channels:
  bookingConfirmed:
    address: service.booking.confirmed.v1
    messages: { BookingConfirmed: { $ref: "#/components/messages/BookingConfirmed" } }
operations:
  bookingConfirmed:
    action: send
    channel: { $ref: "#/channels/bookingConfirmed" }
    x-trace: API-bookingConfirmed
    x-derived-from:
      - { id: DM-Booking, version: <ks-trace version> }
      - { id: REQ-012, version: <ks-trace version> }
```
