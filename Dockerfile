FROM python:3.13-slim
RUN pip install --no-cache-dir pika==1.3.2 opentelemetry-sdk==1.39.1 opentelemetry-exporter-otlp-proto-http==1.39.1 prometheus-client==0.23.1
WORKDIR /app
COPY telemetry.py pulse.py services.py index.html ops.html shop.html ./
ENTRYPOINT ["python","-u","services.py"]
