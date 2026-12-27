# PULSE · Phase 7 benchmark

Open report.html locally. To verify the captured run without Docker, run `python3 analyze.py` from this folder. Use standard Python with assertions enabled. The script checks the request keys, event sequence, worker ledgers, reservations, remaining stock and dispatch backlog. Broker observations are in results/queues.txt.

## Repeating the test

Use a fresh copy of this benchmark directory under PULSE to keep captured results intact. The commands below create that copy. Run from the original benchmark folder with the local Colima profile running and the required images and build layers cached.

```sh
export BENCH_PROJECT=pulse10krun$(date +%s)
mkdir "../$BENCH_PROJECT"
cp bench *.py *.sh compose.yml "../$BENCH_PROJECT/"
cd "../$BENCH_PROJECT"
mkdir results
./bench build gateway
./bench up -d --pull never
./bench logs --tail 3 gateway inventory payment invoice
# Wait until all four services report connected before proceeding.
sh sample.sh >results/resources.txt &
sampler=$!
./bench exec -T gateway python -u - <load.py >results/load.jsonl
wait "$sampler"
python3 collect.py
python3 analyze.py
./bench exec -T broker rabbitmqctl list_queues name messages_ready messages_unacknowledged >results/queues.txt
./bench stop
```

If the load generator fails, stop the sampler before retrying. The sampler waits for 10,000 completions. Each run needs fresh stock and empty databases. Stopping preserves volumes. The original project is pulse10k. No host ports are exposed. The captured report is specific to the first run.

## Scope

Six concurrent Python HTTP clients ran inside the gateway container. The checkout route, SQLite transactions, durable RabbitMQ delivery, all three workers, and OpenTelemetry export to a separate Jaeger instance were active. Trace retention was reduced to 150. No separate Grafana or Prometheus was added to this benchmark. The normal PULSE stack shared the two-CPU, 2 GiB VM. The only application change was configurable initial capacity. Every order used one Ink unit and simulated payment approval. Repeat submissions used the first 100 tokens after the unique burst. No deliberate outages.

HTTP latency runs from client request to parsed acceptance. Order latency runs from the accepted event through the gateway's invoice event. Stage times include waiting for dispatch, queues, workers and replies. Overall elapsed time begins when the client starts and ends at the final invoice event. Percentiles use nearest rank. Resource peaks are sums of Docker stats for six test containers, including the load process, sampled after submission began. Samples can miss brief peaks. 100% CPU is one logical CPU. Neither full VM overhead nor the existing stack is counted.
