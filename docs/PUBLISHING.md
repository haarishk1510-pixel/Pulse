# GitHub publication checklist

**Suggested repository name**
`pulse-order-processing`

**About**
Local RabbitMQ order-processing lab with idempotent workers, failure injection, OpenTelemetry traces and reproducible 10,000-order benchmarks.

**Topics**
`python` `rabbitmq` `distributed-systems` `event-driven-architecture` `docker-compose` `sqlite` `opentelemetry` `jaeger` `prometheus` `grafana` `chaos-engineering` `performance-testing`

## Before publishing

1. Use the PULSE folder as the repository root. Review `git status`, `git log -1 --format=fuller`, `git ls-files` and `git remote -v`. Check the commit email before making it public.
2. Run `python3 verify_release.py`. Inspect screenshots, synthetic benchmark records and local-only links. The dashboard is accessible only on a computer running the lab.
3. Choose visibility and licensing yourself. No project license has been selected. A public repository exposes the full history and committed data.
4. Create an empty repository on GitHub without initializing a README, license or gitignore. Copy its URL. If no origin is configured, run the following yourself after replacing the placeholder.

```sh
git remote add origin YOUR_REPOSITORY_URL
git remote -v
git push -u origin main
```

5. Add the About text and topics. Use [the comparison image](images/comparison.png) or [operations](images/operations.png) as a social preview. Verify the README links and Mermaid diagram on GitHub.
6. The workflow is manual. Run **Verify PULSE** from Actions if desired after reviewing account usage and billing. No hosted badge is included.

## Suggested project announcement

I built PULSE to explore what happens when a payment commits but its message comes back. The lab uses Python, RabbitMQ and SQLite, with Jaeger traces and Grafana dashboards. In a local burst test, I reduced the time to finish 10,000 simulated orders from 85.18 to 23.72 seconds. A repeat took 23.63 seconds. HTTP p95 increased, so I published the latency and resource trade-offs alongside the results.
