import os
import time
import random
import httpx
import redis
import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, Gauge
from prometheus_fastapi_instrumentator import Instrumentator
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

tracer_provider = TracerProvider(
    resource=Resource.create({"service.name": "order-api"})
)
otlp_exporter = OTLPSpanExporter(endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317"))
tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
trace.set_tracer_provider(tracer_provider)

app = FastAPI(title="Order API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FastAPIInstrumentor.instrument_app(app)
HTTPXClientInstrumentor().instrument()
RedisInstrumentor().instrument()

# Prometheus custom metrics
orders_created = Counter("orders_created_total", "Total orders created", ["status"])
cache_hits = Counter("cache_hits_total", "Cache hit count")
cache_misses = Counter("cache_misses_total", "Cache miss count")
external_api_calls = Counter("external_api_calls_total", "Calls to external API", ["status"])
order_duration = Histogram("order_processing_seconds", "Order processing time", buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0])
queue_depth_gauge = Gauge("order_queue_depth", "Current Redis queue depth")

# Instrumentator handles default HTTP metrics + /metrics endpoint
Instrumentator().instrument(app).expose(app, include_in_schema=False)

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
POSTGRES_DSN = os.getenv("POSTGRES_DSN", "dbname=orders user=postgres password=postgres host=postgres")
EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL", "http://mock-external-api:8001")

r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)
tracer = trace.get_tracer(__name__)


def get_db():
    return psycopg2.connect(POSTGRES_DSN)


class OrderRequest(BaseModel):
    user_id: str
    product_id: str
    quantity: int = 1


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products")
def list_products():
    cache_key = "products:list"
    cached = r.get(cache_key)
    if cached:
        cache_hits.inc()
        return {"source": "cache", "products": eval(cached)}

    cache_misses.inc()
    with tracer.start_as_current_span("list_products") as span:
        external_api_calls.labels(status="request").inc()
        resp = httpx.get(f"{EXTERNAL_API_URL}/products", timeout=5)
        if resp.status_code >= 400:
            external_api_calls.labels(status="error").inc()
        else:
            external_api_calls.labels(status="success").inc()
        resp.raise_for_status()
        data = resp.json()
        r.setex(cache_key, 30, str(data))
        span.set_attribute("products.count", len(data))
        return {"source": "external", "products": data}


@app.get("/products/{product_id}")
def get_product(product_id: str):
    cache_key = f"product:{product_id}"
    cached = r.get(cache_key)
    if cached:
        cache_hits.inc()
        return {"source": "cache", "product": eval(cached)}

    cache_misses.inc()
    with tracer.start_as_current_span("get_product") as span:
        span.set_attribute("product.id", product_id)
        external_api_calls.labels(status="request").inc()
        resp = httpx.get(f"{EXTERNAL_API_URL}/products/{product_id}", timeout=5)
        if resp.status_code == 404:
            raise HTTPException(404, "Product not found")
        if resp.status_code >= 400:
            external_api_calls.labels(status="error").inc()
        else:
            external_api_calls.labels(status="success").inc()
        resp.raise_for_status()
        data = resp.json()
        r.setex(cache_key, 60, str(data))
        return {"source": "external", "product": data}


@app.post("/orders")
def create_order(order: OrderRequest):
    with tracer.start_as_current_span("create_order") as span:
        span.set_attribute("order.user_id", order.user_id)
        span.set_attribute("order.product_id", order.product_id)
        span.set_attribute("order.quantity", order.quantity)

        start = time.time()
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO orders (user_id, product_id, quantity, status) VALUES (%s, %s, %s, 'pending') RETURNING id",
            (order.user_id, order.product_id, order.quantity)
        )
        order_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()

        r.rpush("orders:pending", order_id)
        order_duration.observe(time.time() - start)
        orders_created.labels(status="pending").inc()
        queue_depth_gauge.set(r.llen("orders:pending"))

        span.set_attribute("order.id", order_id)
        return {"order_id": order_id, "status": "pending"}


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        raise HTTPException(404, "Order not found")
    return dict(row)


@app.get("/orders")
def list_orders():
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 100")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]
