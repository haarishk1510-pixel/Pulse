# Run PULSE locally

Use a Docker engine with Compose v2 or later, a browser and internet access for the initial image and dependency downloads. Python 3.13 was used for host-side verification. The measured environment was an Apple M4 Mac with a two-vCPU, 2 GiB Colima VM. These are test settings, not minimum requirements.

## First run

Run commands from the folder containing `compose.yaml`. On the original Mac, use this block to select the dedicated profile for this terminal only. Skip it if using another local Docker engine.

```sh
colima start --profile pulse --cpu 2 --memory 2 --disk 12 --activate=false
export DOCKER_CONTEXT=colima-pulse
```

If the VM is already running, only the export is needed. Check that the selected context is local before starting.

```sh
docker context show
docker compose config --quiet
docker compose pull broker jaeger prometheus grafana
docker compose build gateway
docker compose up -d --pull never
docker compose ps
```

The gateway build supplies the same image for the three workers. Eight containers should be running. Workers retry while RabbitMQ starts. Wait for **All consumers online** at [Operations](http://127.0.0.1:8767/). Use the numeric host because the API checks the browser origin. Try the [store](http://127.0.0.1:8767/shop) and check [Prometheus targets](http://127.0.0.1:9090/targets) after two scrapes.

## Daily use

With the correct context selected, use `docker compose up -d --pull never` to resume. Rebuild the gateway after editing Python or HTML, then run the same startup command. Use `docker compose logs --tail 30 gateway inventory payment invoice` to inspect connection problems.

Stop with `docker compose stop`. Optionally run `colima stop --profile pulse`. Keep the order, stock, payment, invoice and RabbitMQ volumes together. Removing individual volumes can cause missing or mismatched results. Prometheus has a separate metrics volume. Jaeger stores traces in memory.

## Data and costs

A fresh store starts with 100 shared units. Each successful unit consumes one. The benchmark stack uses a separate Compose project, broker and databases. Running the lab uses local CPU, memory, storage and electricity. It provisions no billable cloud infrastructure. The optional scripts that restart containers or launch benchmarks explicitly select the `colima-pulse` context. Review [Testing](TESTING.md) before running them.
