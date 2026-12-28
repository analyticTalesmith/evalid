"""Composition root for the Ollama demo (`evalid-demo`)."""

import os
import sys

DEMO_EXTRA = (
    'evalid-demo needs the optional extra: `pip install "evalid[demo]"`, or in a '
    "checkout of the repository `uv sync` (DR-0039)."
)


def main() -> None:
    """Run one local model step and print its result."""
    try:
        from evalid.gateway import ModelGateway
        from evalid.ollama import OllamaProvider
        from evalid.telemetry import create_tracer_provider
    except ImportError:
        print(DEMO_EXTRA, file=sys.stderr)
        raise SystemExit(2) from None

    provider = create_tracer_provider(
        os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
    )
    try:
        gateway = ModelGateway(
            OllamaProvider(os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")),
            provider.get_tracer("evalid.agent"),
        )
        result = gateway.complete(
            "Say hello in one short sentence.",
            os.environ.get("OLLAMA_MODEL", "qwen3:1.7b"),
        )
        print(result.text)
    finally:
        provider.shutdown()
