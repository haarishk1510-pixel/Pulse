#!/bin/sh
cd "$(dirname "$0")"
while true; do
  date -u +%s
  ./bench stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}' || exit 1
  grep -q '"complete": 10000' results/load.jsonl && break
  sleep 3
done
