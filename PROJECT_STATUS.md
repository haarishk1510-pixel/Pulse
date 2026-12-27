# Project status

The local implementation includes the storefront, operations dashboard, independent RabbitMQ workers, tracing, metrics, fault injection and benchmark tooling. The [portfolio](docs/PORTFOLIO.md) describes the demonstration path.

| Evidence | Scope |
|---|---|
| [Benchmark comparison](BENCHMARKS.md) | Three isolated 10,000-order bursts, one baseline and two optimized |
| [Process crashes](RECOVERY.md#infrastructure-failure-and-recovery-testing) | Six automatic restarts of affected service groups, one controlled outage and a control checkout. All 71 orders reconciled. |
| [Recovery exercises](RECOVERY.md) | Local redelivery, decline compensation, delayed processing and replay |
| [Operations screenshot](docs/images/operations.png) | Regular lab, separate from benchmark data |
| [Monitoring screenshot](docs/images/grafana.png) | Six provisioned panels with local samples |

Known limits include a single broker, one host, simulated financial operations, no login, finite stock and in-memory traces. Blocked invoices are held by the coordinator. There is no dedicated dead-letter queue. No public deployment or hosted CI result is claimed.
