# Architecture

## Thesis

Traditional tracing explains what services did. AgentFlight records the observable evidence
needed to explain how user intent became actions and whether the result satisfied that intent.
It does not capture or reconstruct hidden chain-of-thought.

## Domain boundaries

- A **journey** is one attempt to satisfy a user intent.
- An **event** is an immutable observed fact within a journey.
- An **evaluation** is an event containing evidence and a conclusion about a journey.
- A **replay** is a new journey with explicit lineage to a source journey.
- A **comparison** is a derived view and never alters either journey.

## Event guarantees

- Event IDs are client-generated UUIDs for idempotency.
- Sequence numbers are server-assigned and monotonic within a journey.
- Event names are extensible dotted strings.
- Payload schemas are versioned independently using `schema_version`.
- Stored events are append-only. Corrections are represented by later events.
- Timestamps from the source and ingestion service are stored separately.

## Sensitive data boundary

Redaction happens in the SDK before data crosses the process boundary. The API may later apply
defence-in-depth redaction, but server-side redaction cannot undo transmission of a secret.
Redaction records will eventually identify the applied rule and JSON location without retaining
the original value.

## Replay safety

Tools are classified as `read_only`, `reversible`, `irreversible`, or `sensitive`. Version 0.1
will replay recorded or mocked tool results only. Live replay is deny-by-default and is not part
of the initial release.

## OpenTelemetry

A journey maps to a trace and model/tool operations map to spans. Trace identifiers are retained
for correlation, while the richer journey event stream remains the behavioural record.

