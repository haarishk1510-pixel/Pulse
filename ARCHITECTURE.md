# Order processing and failure boundaries

The browser talks only to the gateway for order operations. Arrows below show command and reply paths. Each application service has its own SQLite volume.

```mermaid
flowchart LR
    UI["Storefront and Operations"] -->|HTTP| G["Gateway"]
    G --- O[(Orders and outbox)]
    G -->|Commands| B["RabbitMQ"]
    B --> I["Inventory"]
    B --> P["Payment"]
    B --> V["Invoice"]
    I --- S[(Reservations)]
    P --- L[(Payment ledger)]
    V --- R[(Invoice ledger)]
    I -->|Result| B
    P -->|Result| B
    V -->|Result| B
    B -->|Reply queue| G
```

## Four milestones in a successful order

The timeline records four milestones. Each involves independent local transactions across the participating services.

1. **Accepted.** The gateway validates quantities, prices the basket from its catalogue and records an order, event and pending command atomically. A repeated request with the same key and matching basket returns the same ID.
2. **Reserved.** Inventory checks a counter maintained by reservation triggers. A sold-out order stops before payment. Reservations are shared across finishes.
3. **Paid.** Payment records a simulated charge. A decline causes the gateway to request a compensating release from inventory. The order becomes declined once the release is confirmed.
4. **Invoiced.** The worker records the amount. The gateway updates its projection and the shopper can download a text invoice. A simulated outage schedules retries after two and four seconds. After three failures the order becomes blocked until replay.

## Why redelivery is safe in this model

The command sequence is the worker's deduplication key. The worker writes the result and domain change in the same transaction. It publishes a persistent reply with publisher confirms before acknowledging the command. If the reply is lost after commit, a repeated sequence reads the saved result. A stale reply cannot advance the gateway again because the matching outbox row is already gone.

The dispatcher confirms publications before marking a batch sent. A crash between those steps can repeat a published prefix. The system therefore assumes at-least-once delivery. A real external payment provider would need its own idempotency contract and reconciliation process.

## Performance and observability

The gateway allows 64 unacknowledged deliveries and each worker allows 12. Each consumer still executes callbacks serially. SQLite uses write-ahead logging and long-running consumers reuse thread-local connections. The dispatcher updates up to 20 confirmed outbox rows together.

OpenTelemetry propagates W3C trace context through RabbitMQ headers and persisted order state. Jaeger retains up to 2,000 traces in memory in the regular stack. Prometheus scrapes internal port 9100 every five seconds. Its retention settings are 48 hours and 400 MB. Grafana provisions six panels from [the dashboard definition](monitoring/boards/operations.json).

Queue depth counts ready messages. It excludes in-flight messages and the gateway's pending outbox. A connected consumer can still be slow. Handler p95 covers worker execution and reply confirmation. Order p95 includes queueing, retries and recovery.

## Source guide

| File | Responsibility |
|---|---|
| [pulse.py](pulse.py) | HTTP routes, catalogue, gateway schema, order transitions and prototype |
| [services.py](services.py) | Worker databases, command dispatch, queue monitoring and fault injection |
| [telemetry.py](telemetry.py) | Trace propagation, counters and histograms |
| [ops.html](ops.html) and [shop.html](shop.html) | Operations and customer interfaces |
| [compose.yaml](compose.yaml) | Local network, loopback ports and persistence |
