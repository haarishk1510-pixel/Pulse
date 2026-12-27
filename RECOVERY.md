# Recovery drills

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
