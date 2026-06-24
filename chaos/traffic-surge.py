#!/usr/bin/env python3
"""
Incident 003: 10x Traffic Surge

Rapidly fires orders to simulate a flash sale or DDOS-like event.
Observe: autoscaling (if configured), queue depth, error rates.
"""
import httpx
import time
import threading
import sys
import random

API_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
DURATION = int(sys.argv[2]) if len(sys.argv) > 2 else 120
TARGET_RATE = int(sys.argv[3]) if len(sys.argv) > 3 else 1000  # req/s

PRODUCT_IDS = [f"prod-{i}" for i in range(1, 6)]
stop = threading.Event()


def send_orders():
    client = httpx.Client(timeout=10)
    while not stop.is_set():
        try:
            product_id = random.choice(PRODUCT_IDS)
            resp = client.post(
                f"{API_URL}/orders",
                json={
                    "user_id": f"user-{random.randint(1, 1000)}",
                    "product_id": product_id,
                    "quantity": random.randint(1, 3),
                },
            )
            resp.raise_for_status()
        except Exception:
            pass
    client.close()


def monitor():
    client = httpx.Client(timeout=5)
    start = time.time()
    last_total = 0
    while not stop.is_set():
        time.sleep(2)
        elapsed = time.time() - start
        rate = 0
        errors = 0
        try:
            resp = client.get(f"{API_URL}/health")
            status = resp.status_code
        except Exception:
            status = 0
        sys.stdout.write(
            f"\r[Running] {int(elapsed)}s / {DURATION}s | "
            f"API health: {'OK' if status == 200 else 'DOWN'} | "
            f"Target: {TARGET_RATE} req/s"
        )
        sys.stdout.flush()
        if elapsed > DURATION:
            stop.set()
            break
    client.close()


print(f"=== Incident 003: 10x Traffic Surge ===")
print(f"Target: {API_URL} | Rate: {TARGET_RATE} req/s | Duration: {DURATION}s")
print("")

num_workers = max(1, TARGET_RATE // 100)
print(f"Starting {num_workers} worker threads...")

threads = []
for _ in range(num_workers):
    t = threading.Thread(target=send_orders, daemon=True)
    t.start()
    threads.append(t)

try:
    monitor()
except KeyboardInterrupt:
    stop.set()

print("\n\nDone. Traffic surge test finished.")
