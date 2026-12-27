# PULSE · Local order lab

Run `python3 pulse.py` from this directory and open http://127.0.0.1:8765 in a browser. Stop with Ctrl+C. Python 3.10+ is recommended. No packages, cloud accounts or API keys are needed. Run `python3 -m unittest -v` for isolated tests.

## Try a recovery drill

Select **Invoice outage** and place an order. The stock count falls by one and one simulated payment is recorded. After two retries (2 and 4 seconds), the invoice is blocked. Choose **Restore & replay**. The order completes without another payment or stock change. A declined payment instead releases the reservation.

## How it works

A Python HTTP server and one background thread share a SQLite file (pulse.db). Each order row stores the current stage and the next scheduled execution time. Each transition, its event and any local side effects commit together. Restarting the server resumes pending work. Unique request tokens deduplicate repeated submissions with the same token. Payment and invoice records are unique per order.

The dashboard polls twice a second and lists the latest 80 events. The lab starts with 100 units. There is no reset on restart. To start fresh, stop the server and rename pulse.db to an unused backup filename.

## Scope

Local simulation only. Invoices are database records. No PDF, real payment, email or external service is involved. The single worker and SQLite transaction boundary do not demonstrate distributed delivery guarantees. The [current stack](README.md) adds separate RabbitMQ workers, durable event publication and consumer deduplication.
