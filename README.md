# PULSE

**A local order-processing lab for testing what happens when a message arrives twice.**

PULSE takes a simulated headphone purchase through inventory reservation, payment and invoicing. You can interrupt the flow after a payment commits, watch RabbitMQ redeliver the command and check whether the payment worker reuses its stored result.

[Run locally](SETUP.md) · [Architecture](ARCHITECTURE.md) · [Benchmark evidence](BENCHMARKS.md) · [Demo walkthrough](docs/PORTFOLIO.md) · [API](API.md)

![PULSE operations dashboard showing the four consumers, order statistics, chaos controls and event stream](docs/images/operations.png)

## Infrastructure failure and recovery

With ten orders in flight, I killed the gateway, all three workers and RabbitMQ together. Docker restarted all five processes. **All ten orders finished and all four consumers reconnected within 3.71 seconds** in that run.

| Experiment | Outcome |
|---|---|
| Six abrupt crashes, ten orders each | 60/60 completed after automatic restarts. Observed batch recovery ranged from 1.23 to 5.39 s. |
| Payment and broker deliberately stopped | Five queued messages survived. The gateway held five more commands until the broker was restarted. All ten orders finished after payment restarted. |
| Post-recovery checkout | One additional order completed normally. |

The ledger audit accounted for **71/71 orders with no duplicate simulated payments**. The single-host lab retained its disks throughout. [Review the method and timings](RECOVERY.md#infrastructure-failure-and-recovery-testing) · [Inspect the captured results](docs/results/crash-recovery.json)

## Try a payment failure

Start the stack with the [setup guide](SETUP.md). Open [Operations](http://127.0.0.1:8767/) on the machine running PULSE.

1. In **Chaos simulator**, select **Payment**, **Requeue after commit** and **3 seconds**. Click **Run drill** once.
2. Follow the order ID. After writing the payment, the worker asks RabbitMQ to deliver the same command again.
3. Look for one suppressed duplicate and a completed order. Open the order timeline, then **Open in Jaeger**. The second payment span should have both `messaging.redelivered` and `pulse.cached` set to true.
4. Verify that simulated payments increased by ₹2,499 and stock decreased by one. The [recovery guide](RECOVERY.md) includes a read-only ledger check.

The drill uses one unit of local inventory. No card, cloud account or hosted service is required.

## What the benchmark showed

A single-host burst of 10,000 approved orders finished in **23.72 seconds**, down from **85.18 seconds**. A second optimized run finished in **23.63 seconds**. All three runs reconciled every order against reservations, payments and invoices.

| Metric | Baseline | Optimized | Repeat |
|---|---:|---:|---:|
| Completed orders per second | 117.39 | 421.64 | 423.14 |
| Order p95, acceptance to invoice | 77.76 s | 17.86 s | 17.82 s |
| HTTP acceptance p95 | 9.13 ms | 18.82 ms | 10.56 ms |

The optimized workers used more CPU and HTTP p95 rose in both reruns. These numbers describe a local burst. [See the methodology, raw data and trade-offs](BENCHMARKS.md).

![Cumulative invoice chart comparing the baseline with two optimized runs](docs/images/comparison.png)

## How it works

The Python gateway writes each order and its next command in one SQLite transaction. Three independent workers consume RabbitMQ messages and store the outcome alongside their local database changes. The gateway advances an order only when a reply matches its outstanding command. [Follow the transaction](ARCHITECTURE.md).

| Surface | What to inspect |
|---|---|
| [Storefront](http://127.0.0.1:8767/shop) | Build a basket, choose a payment scenario, track the order and download a text invoice. |
| [Operations](http://127.0.0.1:8767/) | Inspect queue depth, consumer presence, retries, order timelines and fault drills. |
| [Jaeger](http://127.0.0.1:16686/) | Follow OpenTelemetry spans through dispatch, worker execution and replies. |
| [Grafana](http://127.0.0.1:3300/d/pulse/operations) | Compare worker duration, outcomes, memory and queue metrics collected by Prometheus. |

<details>
<summary>Storefront, mobile and monitoring screenshots</summary>

![Headphone catalogue with six finishes](docs/images/store.png)

<img src="docs/images/mobile.png" width="300" alt="Mobile shopping portal">

![Grafana dashboard with six panels for the PULSE services](docs/images/grafana.png)

</details>

## Running and reviewing the project

- [Setup and shutdown](SETUP.md) · [Test commands](TESTING.md) · [Failure recovery](RECOVERY.md)
- [Security and data boundaries](SECURITY.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Implementation status](PROJECT_STATUS.md)
- [Portfolio case study](docs/PORTFOLIO.md) · [GitHub publication checklist](docs/PUBLISHING.md)

The lab runs on a single Docker host. Keep its unauthenticated controls on loopback. Payments and deliveries are simulated. The older [single-process prototype](PHASE1.md) is optional and uses a separate database.
