import os
import time
import random
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

tracer_provider = TracerProvider(
    resource=Resource.create({"service.name": "mock-external-api"})
)
otlp_exporter = OTLPSpanExporter(endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317"))
tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
trace.set_tracer_provider(tracer_provider)

app = FastAPI(title="Mock External API")
FastAPIInstrumentor.instrument_app(app)

LATENCY_MS = int(os.getenv("EXTERNAL_API_LATENCY_MS", "0"))
ERROR_RATE = float(os.getenv("EXTERNAL_API_ERROR_RATE", "0.0"))

PRODUCTS = [
    {"id": "prod-1", "name": "Widget", "price": 9.99, "stock": 100},
    {"id": "prod-2", "name": "Gadget", "price": 24.99, "stock": 50},
    {"id": "prod-3", "name": "Doohickey", "price": 4.99, "stock": 200},
    {"id": "prod-4", "name": "Thingamajig", "price": 14.99, "stock": 75},
    {"id": "prod-5", "name": "Whatchamacallit", "price": 39.99, "stock": 25},
]


@app.get("/products")
def get_products():
    if LATENCY_MS > 0:
        time.sleep(LATENCY_MS / 1000.0)
    if random.random() < ERROR_RATE:
        from fastapi import HTTPException
        raise HTTPException(500, "Simulated upstream error")
    return PRODUCTS


@app.get("/products/{product_id}")
def get_product(product_id: str):
    if LATENCY_MS > 0:
        time.sleep(LATENCY_MS / 1000.0)
    if random.random() < ERROR_RATE:
        from fastapi import HTTPException
        raise HTTPException(500, "Simulated upstream error")
    for p in PRODUCTS:
        if p["id"] == product_id:
            return p
    from fastapi import HTTPException
    raise HTTPException(404, "Product not found")
