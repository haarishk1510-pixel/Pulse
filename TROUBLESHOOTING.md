# Troubleshooting

| Symptom | Check | Next action |
|---|---|---|
| Docker daemon unreachable | `docker context show` | Start the profile and select it in the current terminal using [Setup](SETUP.md). |
| Missing local image | `docker compose images` | Pull the four infrastructure images and build gateway before using the no-pull startup command. |
| Checkout returns 403 | Browser address and request headers | Open the numeric 127.0.0.1 address and use the headers in [API](API.md). |
| Missing consumer | `docker compose ps` and service logs | Allow broker startup to finish. Start a stopped worker with `docker compose start payment` for the payment example. |
| Empty queues but pending orders | Gateway pending dispatch counter | Wait for scheduled retries. Check outbox processing and gateway logs before replaying anything. |
| Blocked invoice | Order timeline | Use Restore & replay. Creating a new checkout would create another order. |
| Jaeger trace missing | Trace ID and Jaeger uptime | Wait for export. Older traces expire or disappear when Jaeger restarts. |
| Grafana p95 is blank | Prometheus targets and recent traffic | Allow two scrapes and submit a test purchase if the lab is idle. |
| Inventory exhausted | Available units and active reservations | Use a separate fresh lab for a new dataset. Keep all current volumes together. |

Avoid deleting volumes as a troubleshooting shortcut. A broker restart can recover queued messages only when its data is preserved.
