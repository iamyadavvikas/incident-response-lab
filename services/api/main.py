import os
import time
import random
import httpx
import redis
import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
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

FastAPIInstrumentor.instrument_app(app)
HTTPXClientInstrumentor().instrument()
RedisInstrumentor().instrument()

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


@app.on_event("startup")
def startup():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY,
            user_id VARCHAR(64),
            product_id VARCHAR(64),
            quantity INTEGER,
            status VARCHAR(32) DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)
    conn.commit()
    cur.close()
    conn.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    import prometheus_client
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/products")
def list_products():
    cache_key = "products:list"
    cached = r.get(cache_key)
    if cached:
        return {"source": "cache", "products": eval(cached)}

    with tracer.start_as_current_span("list_products") as span:
        resp = httpx.get(f"{EXTERNAL_API_URL}/products", timeout=5)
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
        return {"source": "cache", "product": eval(cached)}

    with tracer.start_as_current_span("get_product") as span:
        span.set_attribute("product.id", product_id)
        resp = httpx.get(f"{EXTERNAL_API_URL}/products/{product_id}", timeout=5)
        if resp.status_code == 404:
            raise HTTPException(404, "Product not found")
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
