import os
import time
import random
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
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
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
FastAPIInstrumentor.instrument_app(app)

simulated_latency = Histogram("external_api_latency_seconds", "Simulated latency per request", buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 3.0])
simulated_errors = Counter("external_api_errors_total", "Simulated error count")
Instrumentator().instrument(app).expose(app, include_in_schema=False)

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
        simulated_latency.observe(LATENCY_MS / 1000.0)
    if random.random() < ERROR_RATE:
        simulated_errors.inc()
        raise HTTPException(500, "Simulated upstream error")
    return PRODUCTS


@app.get("/products/{product_id}")
def get_product(product_id: str):
    if LATENCY_MS > 0:
        time.sleep(LATENCY_MS / 1000.0)
        simulated_latency.observe(LATENCY_MS / 1000.0)
    if random.random() < ERROR_RATE:
        simulated_errors.inc()
        raise HTTPException(500, "Simulated upstream error")
    for p in PRODUCTS:
        if p["id"] == product_id:
            return p
    raise HTTPException(404, "Product not found")
