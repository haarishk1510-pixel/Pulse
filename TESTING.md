# Verification

Run `python3 verify_release.py` from the repository root with Python 3.13 and assertions enabled. This runs the five unit tests, rechecks the three captured datasets in temporary folders and validates documentation links. It needs no network, cloud credentials or running containers.

## Optional live checks

Start the stack first. Run one test at a time without concurrent purchases. Each test creates permanent simulated orders.

| Command | What changes | Expected outcome |
|---|---|---|
| `python3 drill.py` | Stops payment and restarts the dedicated Colima broker. Requires at least three units. | Three orders, two payments and two units consumed |
| `python3 verify_monitoring.py` | Creates an invoice outage and replays it after two retries | One unit consumed, connected trace and six panel queries with data |
| `python3 verify_chaos.py` | Runs three fault scenarios and a control purchase | Four units consumed and duplicate counts checked |

The monitoring script needs at least two Prometheus scrapes before it runs. The broker drill explicitly selects `colima-pulse`. The original [prototype](PHASE1.md) cannot run these distributed tests.

See [benchmark evidence](BENCHMARKS.md) for isolated load testing. The GitHub workflow performs offline checks only. Hosted execution has not been verified.

The offline checker also validates the [crash evidence](docs/results/crash-recovery.json) against the recovery guide and portfolio. It checks 71 distinct IDs, six process restart records, final queue counts and aggregate totals. It does not terminate processes or repeat the live ledger audit.
