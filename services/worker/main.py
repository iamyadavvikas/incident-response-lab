import os
import time
import json
import redis
import httpx
import psycopg2
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

tracer_provider = TracerProvider(
    resource=Resource.create({"service.name": "order-worker"})
)
otlp_exporter = OTLPSpanExporter(endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317"))
tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
trace.set_tracer_provider(tracer_provider)
RedisInstrumentor().instrument()

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
POSTGRES_DSN = os.getenv("POSTGRES_DSN", "dbname=orders user=postgres password=postgres host=postgres")
EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL", "http://mock-external-api:8001")

r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)
tracer = trace.get_tracer(__name__)

PROCESSING_TIME = float(os.getenv("WORKER_PROCESSING_TIME", "0.1"))


def process_order(order_id):
    with tracer.start_as_current_span("process_order") as span:
        span.set_attribute("order.id", order_id)

        time.sleep(PROCESSING_TIME)

        conn = psycopg2.connect(POSTGRES_DSN)
        cur = conn.cursor()
        cur.execute("UPDATE orders SET status = 'completed' WHERE id = %s", (order_id,))
        conn.commit()
        cur.close()
        conn.close()

        span.set_attribute("order.status", "completed")


def main():
    print("Worker started, watching orders:pending")
    while True:
        try:
            _, order_id = r.brpop("orders:pending", timeout=5)
            if order_id:
                order_id = int(order_id)
                print(f"Processing order {order_id}")
                process_order(order_id)
                print(f"Order {order_id} completed")
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(1)


if __name__ == "__main__":
    main()
