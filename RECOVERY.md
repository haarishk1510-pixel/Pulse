# Recovery drills

## Infrastructure failure and recovery testing

**All 71 simulated purchases reconciled.** The isolated test used the local application images, a separate RabbitMQ broker and fresh persistent volumes. It covered 60 orders interrupted by process crashes, 10 affected by a controlled outage and one post-recovery checkout.

### Six abrupt process crashes

Each run began with ten accepted orders still processing. The test sent SIGKILL to the selected container processes. Docker's `unless-stopped` policy restarted them without operator intervention. Each target received a new process ID and its restart counter increased by one.

| Processes terminated | Order IDs | Stage at last observation before crash | Batch recovery |
|---|---:|---|---:|
| Inventory | 1–10 | 10 inventory | 1.93 s |
| Payment | 11–20 | 10 payment | 1.24 s |
| Invoice | 21–30 | 9 payment, 1 invoice | 1.23 s |
| Gateway | 31–40 | 10 payment | 1.44 s |
| RabbitMQ | 41–50 | 10 payment | 5.39 s |
| Gateway, inventory, payment, invoice and RabbitMQ together | 51–60 | 10 payment | **3.71 s** |

Timing started when the test initiated the kill through Colima. It ended when the gateway reported ten completed orders and all four consumers registered. It includes command and polling overhead. For individual worker crashes and the combined crash, a timed post-commit hold kept one command awaiting acknowledgement.

Each row is a single observation. The broker-only run took longer than the combined run. These measurements cannot establish which failure usually recovers faster or guarantee a recovery deadline.

### Controlled outage and explicit restart

1. With payment stopped, RabbitMQ held **five ready messages** for orders 61–65.
2. With RabbitMQ also stopped, the gateway accepted orders 66–70. Its durable outbox held **five unsent commands**.
3. The operator restarted RabbitMQ while payment remained stopped. The queue grew to **ten ready messages**, combining the retained messages and newly dispatched commands.
4. After the operator restarted payment, all ten orders finished. A normal checkout, order 71, also completed.

### How the outcome was checked

The live audit matched each submitted ID and token against the gateway, checked one reserved unit and one ₹2,499 entry in each worker ledger per order, and matched the gateway payment records. It found no missing orders or duplicate simulated charges. Stock fell from 100 to 29 and the simulated payment total was ₹177,429. The outbox was empty. All four queues had one consumer, zero ready messages and zero unacknowledged deliveries.

The [captured JSON](docs/results/crash-recovery.json) contains batch IDs, stage samples, process IDs, restart counts, timings, broker output and aggregate audit results. It excludes checkout tokens and individual ledger rows. The saved data supports checking the reported counts and transitions. Repeating the per-order database audit requires the original lab volumes and request records.

The VM and disks stayed intact. These tests do not establish recovery after host loss, storage corruption or deletion of a volume.

## Interactive application drills

Run on an idle lab. Every successful purchase consumes inventory. In Operations, note the starting stock and simulated payment total.

| Scenario | Action | Evidence |
|---|---|---|
| Decline | Select Payment decline and create a test order | Reservation released, no new charge |
| Failed invoice | Select Invoice outage, wait for Blocked and click Restore & replay | Two scheduled retries, a manual replay and one payment |
| Duplicate reservation | Select Inventory and Duplicate delivery in Chaos simulator | One stock unit consumed and a cached result |
| Delayed message | Select a 15-second delay, then Stop fault | Processing resumes and the order continues |
| Payment redelivery | Select Payment and Requeue after commit | The redelivered command reuses a committed result |

Only the test command is modified. Other orders can queue behind that worker. Stop fault cannot recall copies already sent. Timed holds release on timeout or controller error. The requeue drill uses a negative acknowledgement to exercise redelivery without stopping the worker.

## Verify the ledger

With the correct Docker context selected, this read-only query lists the latest ten payment IDs and simulated INR amounts. Match the ID to the dashboard. A payment row has a unique order ID.

```sh
docker compose exec -T payment python -c "import sqlite3; db=sqlite3.connect('file:/data/service.db?mode=ro',uri=True); print(db.execute('select id,amount from ledger order by id desc limit 10').fetchall())"
docker compose exec -T broker rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
```

For the broker restart test, see [Testing](TESTING.md). The test covers retained volumes. There is no automatic recovery from losing a host or a ledger.
