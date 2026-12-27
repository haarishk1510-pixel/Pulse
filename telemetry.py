from contextlib import contextmanager
import time
from opentelemetry import trace, propagate
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from prometheus_client import start_http_server, Counter, Histogram, Gauge

messages=Counter('pulse_deliveries','Consumed messages including redelivery',['result'])
latency=Histogram('pulse_handler_seconds','Handler duration including reply confirmation')
ready=Gauge('pulse_ready','Messages ready for delivery',['queue'])
consumers=Gauge('pulse_consumers','Connected consumers',['queue'])
sample=Gauge('pulse_queue_sample_timestamp_seconds','Last successful broker observation')
tracer=trace.get_tracer('pulse')

def start(role):
    provider=TracerProvider(resource=Resource.create({'service.name':'pulse-'+role}))
    provider.add_span_processor(BatchSpanProcessor(
        OTLPSpanExporter(endpoint='http://jaeger:4318/v1/traces',timeout=3),
        schedule_delay_millis=500))
    trace.set_tracer_provider(provider)
    start_http_server(9100)

def snapshot(stats):
    for name,v in stats.items():
        ready.labels(name).set(v['ready'])
        consumers.labels(name).set(v['consumers'])
    sample.set(time.time())

def carrier():
    headers={}
    propagate.inject(headers)
    return headers

@contextmanager
def consume(role,headers,m):
    with latency.time(), tracer.start_as_current_span(role+' process',
            context=propagate.extract(headers or {}),kind=trace.SpanKind.CONSUMER) as span:
        span.set_attribute('pulse.order.id',str(m.get('id','legacy')))
        span.set_attribute('pulse.event',m['seq'])
        try:
            yield span
        except Exception:
            messages.labels('exception').inc()
            raise
