from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from evalid.loopback import loopback_http_origin


def create_tracer_provider(
    endpoint: str = "http://localhost:4317", service_name: str = "evalid"
) -> TracerProvider:
    origin = loopback_http_origin(endpoint, "Trace endpoint")

    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=origin)))
    return provider
