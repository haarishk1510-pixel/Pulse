# PULSE · Portfolio walkthrough

**One-line pitch**
I built a local checkout system that lets me interrupt payment processing, replay messages and verify the outcome against independent service ledgers.

## The engineering story

A fast checkout response initially hid a slow backlog. The gateway accepted 10,000 orders in 7.71 seconds, yet the first invoice took 42.78 seconds. I measured acceptance and completion separately, then changed message prefetch, dispatch batching, SQLite access and inventory accounting. Two fresh runs completed in under 24 seconds. The trade-off was higher sampled CPU and higher HTTP p95.

[Read the measurements](../BENCHMARKS.md) · [View the architecture](../ARCHITECTURE.md)

## What survived a crash?

I interrupted 60 accepted purchases across six process crashes. When I killed all four application processes and RabbitMQ together, the ten orders in that batch finished in **3.71 seconds**. Docker restarted the processes. RabbitMQ and SQLite retained the work.

In a separate controlled outage, I stopped payment and then RabbitMQ. The distinction between the two stores was visible. Five messages were already in RabbitMQ and five new commands were waiting in the gateway database. After I restarted RabbitMQ, I could count all ten in the payment queue before restarting the worker.

The audit covered those 70 purchases and one final control checkout. Each had one reservation, one payment and one invoice. [Read the recovery report](../RECOVERY.md) · [Inspect the run data](results/crash-recovery.json) · [Download the offline portfolio](PULSE-Portfolio.html) and open it in a browser.

## Five-minute demonstration

| Time | Show | Explain |
|---|---|---|
| 0:00–0:45 | [Storefront](http://127.0.0.1:8767/shop) | Submit one simulated purchase. An HTTP acceptance is a promise to process work. |
| 0:45–1:30 | [Operations](http://127.0.0.1:8767/) | Follow the ID from reservation to invoice. Explain the outbox and the reply queue. |
| 1:30–2:45 | Payment requeue drill | Commit a payment, requeue the command and show one suppressed duplicate. Check the [ledger](../RECOVERY.md). |
| 2:45–3:10 | Jaeger | Show the redelivered span and cache hit. |
| 3:10–3:40 | [Crash evidence](results/crash-recovery.json) | Show the changed process IDs for orders 51–60 and the five-to-ten queue transition in the controlled stop log. |
| 3:40–4:40 | [Comparison chart](../benchmark75/comparison.html) | Move the slider to 24 seconds. Both optimized bursts have finished. The baseline has yet to record its first invoice. |
| 4:40–5:00 | Limitations | Discuss the single-host setup, simulated payments and the need for a sustained-load test. |

Allow two stock units. If the stack is unavailable, use the [operations screenshot](images/operations.png), [storefront](images/store.png), [monitoring panels](images/grafana.png) and [benchmark chart](images/comparison.png).

## Résumé bullets

- Built a Python and RabbitMQ checkout lab with independent inventory, payment and invoice workers, a transactional outbox and idempotent command handling.
- Increased completed throughput from 117 to 422 orders/s in a local 10,000-order burst, reducing p95 order latency from 77.76 s to 17.86 s.
- Tested six process crashes and a controlled RabbitMQ outage in a single-host lab, reconciling 71 simulated orders without lost purchases or duplicate charges.
- Instrumented asynchronous processing with OpenTelemetry, Jaeger, Prometheus and Grafana, then tested duplicate deliveries, delayed commands and invoice recovery.

## Interview prompts

**Can a payment message arrive twice?** Yes. The sequence key lets the worker retrieve its earlier result. A real processor would need a matching external idempotency guarantee.

**How did you check for lost work?** I compared request tokens, IDs, quantities, amounts, event order and final queue state across separate exports. Each test had 10,000 unique purchases and 100 repeated submissions.

**What did Docker recover?** It restarted the killed processes. The outbox, durable queues and worker result caches preserved transaction state. The controlled stops required explicit restarts. Losing the VM or disks was outside the test.

**Which optimization mattered most?** The changes were tested as a group. I would isolate prefetch, batching and database changes in separate trials before assigning individual gains.

**How does this differ from AegisCloud?** AegisCloud investigates Kubernetes workload recovery. PULSE investigates transaction correctness when asynchronous work is delayed, repeated or interrupted.
