---
template: openapi-rest
type: contract
title: OpenAPI 3.1 REST contract (RAML on MuleSoft stacks)
best_for: request/response APIs between a UI and its services, or for partners - the default, and what the mocks and ks-trace read
format: YAML, one specs/contracts/<service>.openapi.yaml per service (or <service>.raml on MuleSoft)
recommended: true
---
# OpenAPI REST contract

The skill's standing layout. A MuleSoft stack uses RAML 1.0 with the same trace annotations.

## File outline (`<service>.openapi.yaml`)
- `openapi: 3.1.0`; `info` (title, version, description naming the container from the ARCH view);
  `servers` (placeholders only); `x-template: openapi-rest`.
- `tags`: one per capability group.
- `paths`: per operation `operationId` (camelCase, verb first), `summary`, `tags`, `parameters`, `requestBody`,
  `responses`, **`x-trace: API-<operationId>`**, **`x-derived-from`** (DM and REQ at their versions), `security`.
- `components.schemas`: named after DM entities; `Problem` (RFC 9457: `type, title, status, detail`).
- `components.securitySchemes`: per the spine's auth decision.
- Examples: ≥1 per request and response, synthetic; the business-rule error (422) always.

## Operation checklist

| operationId | Method + path | REQ | DM | Success | Errors |
|---|---|---|---|---|---|

---
Worked fragment (invented):

```yaml
/v1/service-requests:
  post:
    operationId: raiseServiceRequest
    x-trace: API-raiseServiceRequest
    x-derived-from:
      - { id: DM-ServiceRequest, version: <ks-trace version> }
      - { id: REQ-022, version: <ks-trace version> }
    responses:
      "201": { description: Raised, content: { application/json: { schema: { $ref: "#/components/schemas/ServiceRequest" } } } }
      "422":
        description: Outside the 10-working-day window
        content: { application/problem+json: { schema: { $ref: "#/components/schemas/Problem" },
          example: { type: "/problems/window-exceeded", title: "Response window exceeded", status: 422,
                     detail: "Requests must be raised within 10 working days." } } }
```
