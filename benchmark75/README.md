# Phase 7.5 · Local burst comparison

Open comparison.html to inspect the cumulative invoices at any point. Results cover the Phase 7 burst and two optimized bursts. For each, six concurrent clients sent 10,000 unique single-unit approvals and 100 repeated keys. Service counts, checkout route, simulated stage delays, RabbitMQ confirms, OpenTelemetry, stock, and VM settings stayed the same.

## Changes

* Allow up to 64 gateway and 12 worker deliveries in flight. Each consumer still processes callbacks serially. Poll replies without a fixed wait after a dispatch batch.
* Mark up to 20 confirmed outbox rows in one transaction. An interruption can repeat a confirmed prefix. Sequence-based worker deduplication is still required.
* Use SQLite WAL and one reusable connection per long-running consumer thread. HTTP requests retain separate connections.
* Maintain reserved units with transactional insert and delete triggers. Initialize the counter from existing reservations on startup. Remove per-message console printing while keeping trace and metric instrumentation.

## Evidence and tradeoffs

End-to-end throughput was 421.64 and 423.14 orders/s, versus 117.39. HTTP p95 rose from 9.13 ms to 18.82 and 10.56 ms. The optimized runs used more sampled CPU. Four samples per optimized run versus 16 for the baseline make memory and CPU peaks approximate. One baseline and two optimized bursts cannot establish sustained capacity or isolate each change's contribution.

Run these commands from the PULSE root to recheck captured evidence without starting Docker.

```sh
python3 benchmark75/analyze.py
python3 confirm75/analyze.py
python3 benchmark75/compare.py
python3 -m unittest
```

The original application modules are archived under baseline/. Raw traces of requests, event timestamps, ledger exports, resource samples and final queue snapshots live under results/ and ../confirm75/results/. Each test stack was stopped. The normal stack uses its original volumes.

For a new test follow the Phase 7 runbook using a fresh copy of benchmark75 under PULSE. Replace pulse10krun with pulse75run in the export command so the resource parser recognizes its samples. Use the current source for optimized builds. The optional inventory regression runs inside the new stack with `./bench exec -T inventory python - <check_inventory.py` and uses a temporary database.
