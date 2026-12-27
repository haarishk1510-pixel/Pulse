# Benchmark evidence

For the separate 71-order infrastructure test, see [crash recovery measurements](RECOVERY.md#infrastructure-failure-and-recovery-testing). These orders are excluded from the throughput runs below.

**Question:** How long does the last invoice take when six clients submit 10,000 single-unit purchases as fast as the local gateway accepts them?

On the Apple M4 host, the optimized runs finished within 0.09 seconds of each other. The first run increased completion throughput by 259% and reduced p95 order latency by 77% relative to the baseline. These are comparisons of observed bursts, not a capacity guarantee.

![Cumulative invoice count over the three measured runs](docs/images/comparison.png)

| Measurement | [Baseline](benchmark/results/summary.json) | [Optimized](benchmark75/results/summary.json) | [Repeat](confirm75/results/summary.json) |
|---|---:|---:|---:|
| Client start to last invoice | 85.18 s | 23.72 s | 23.63 s |
| First invoice | 42.78 s | 9.77 s | 10.16 s |
| Completed orders/s | 117.39 | 421.64 | 423.14 |
| HTTP acceptances/s | 1,297.64 | 1,640.08 | 1,612.89 |
| HTTP p95 | 9.13 ms | 18.82 ms | 10.56 ms |
| Order p95 | 77.76 s | 17.86 s | 17.82 s |
| Sampled CPU peak | 91.68% | 133.40% | 129.76% |
| Sampled memory peak | 275.61 MiB | 265.36 MiB | 259.35 MiB |
| Resource samples | 16 | 4 | 4 |

## What changed

The gateway previously published batches while accepting only one reply in flight. The baseline first recorded an invoice after 42.78 seconds even though HTTP acceptance finished in 7.71 seconds. The changes increased prefetch, grouped confirmed dispatch updates, reused database connections, enabled WAL and maintained inventory counts incrementally. They were tested together, so the speedup cannot be attributed to any one change.

The programs ran on the same two-vCPU, 2 GiB Colima VM alongside the regular lab. Each isolated stack included RabbitMQ, Jaeger, one gateway and three workers. Clients ran inside the gateway container. No external network, payment provider or browser rendering was timed. A CPU reading of 100% represents one logical CPU. Four samples cannot establish a memory improvement.

## Audit the claim

Each run used fresh stock, 10,000 unique approved checkout requests and 100 repeated tokens. The scripts compare IDs, unit quantities and amounts across gateway orders, reservations, payments and invoices. They require four ordered events per purchase, no outstanding outbox rows and zero remaining units. All 300 repeated requests matched original IDs. The [baseline](benchmark/results/queues.txt), [optimized](benchmark75/results/queues.txt) and [repeat](confirm75/results/queues.txt) broker snapshots show no pending deliveries.

Run `python3 verify_release.py` to check the committed evidence without Docker. Open [the comparison](benchmark75/comparison.html) in a local browser after cloning. GitHub displays HTML as source. See [benchmark methodology](benchmark/README.md) and [optimization notes](benchmark75/README.md) for fresh runs. The [original modules](benchmark75/baseline/) preserve the earlier implementation.
