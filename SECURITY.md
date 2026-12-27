# Security boundaries

PULSE is a single-user local lab. The gateway and monitoring UIs listen on host loopback. RabbitMQ and metrics exporters are internal to Compose. Keep these bindings intact. Do not tunnel the lab to the internet or expose the gateway as a public demo.

- The gateway has no user authentication or authorization. The origin check is a browser safeguard. Other local processes can submit orders and drills.
- Grafana permits anonymous viewing. Jaeger and Prometheus expose diagnostic data. Use synthetic transactions only.
- The store keeps basket and order references in browser storage. Clearing it removes local references without erasing database records. No real cards or addresses are required.
- The repository includes generated test keys such as `bench-00001` for reconciliation. Runtime databases, private configuration, credentials and local environment files should stay outside Git.
- A real deployment would require authenticated access, transport protection, scoped broker credentials, external payment idempotency, data retention controls and tested backups.

No security audit or vulnerability scan is claimed. For a suspected issue, reproduce it locally using synthetic data and remove private details before sharing a report.
