# Gateway API

Base URL is `http://127.0.0.1:8767`. All POST requests require the exact origin above and content type `application/json`. Request bodies are limited to 1,024 bytes. Invalid requests may return 400, 403 or 404. Treat order acceptance as asynchronous.

| Method and path | Purpose |
|---|---|
| GET / and /shop | Operations and storefront HTML |
| GET /catalog | Product codes, INR unit prices and shared stock |
| GET /state | Order IDs, stages, counts and recent events |
| GET /ops | Dashboard data including queues, trace IDs, metrics and drills |
| GET /trace/{id} | Ordered application events for one order |
| GET /hold/{id} | Internal worker poll for an active hold |
| POST /orders | Submit one Ink unit with token and mode |
| POST /checkout | Submit a cart with token and mode |
| POST /history | Look up the first 20 entries from a tokens array |
| POST /drill | Submit one test purchase with token, target, fault and seconds |
| POST /stop | Release a timed hold by numeric id |
| POST /replay | Resume a blocked invoice by numeric id |

## Try an idempotent checkout

Run twice with the same key. Both calls should return HTTP 202 and the same numeric ID. The first call consumes one simulated unit. Use a new key for a different order.

```sh
curl -i http://127.0.0.1:8767/checkout \
  -H 'Origin: http://127.0.0.1:8767' \
  -H 'Content-Type: application/json' \
  -d '{"token":"readme-example-01","mode":"normal","cart":{"ink":1}}'
```

Use a token of 1–100 characters. Basket quantities are integers from 1 to 10 per finish. Modes are `normal`, `decline` and `outage`. Drill targets are `inventory`, `payment` and `invoice`. Faults are `delay`, `requeue` and `duplicate`. Send 3, 5, 10 or 15 for seconds even when duplicate delivery is immediate. Use a unique token for each distinct experiment.
