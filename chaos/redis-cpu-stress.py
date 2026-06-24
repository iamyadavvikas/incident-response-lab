#!/usr/bin/env python3
"""
Incident 001: Redis CPU Saturation

Pumps 10k+ req/sec of Redis operations to saturate CPU.
Simulates a noisy neighbor or a poorly optimized cache layer.
"""
import redis
import time
import threading
import sys

REDIS_HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
DURATION = int(sys.argv[2]) if len(sys.argv) > 2 else 120
TARGET_RATE = int(sys.argv[3]) if len(sys.argv) > 3 else 10000

r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)
stop = threading.Event()

OPERATIONS = [
    lambda: r.set("key", "value"),
    lambda: r.get("key"),
    lambda: r.incr("counter"),
    lambda: r.lpush("list", "item"),
    lambda: r.lrange("list", 0, -1),
    lambda: r.hset("hash", "field", "value"),
    lambda: r.hgetall("hash"),
    lambda: r.sadd("set", "member"),
    lambda: r.smembers("set"),
    lambda: r.zadd("zset", {"member": 1}),
]

import random


def worker():
    while not stop.is_set():
        op = random.choice(OPERATIONS)
        try:
            op()
        except Exception:
            pass


def monitor():
    start = time.time()
    last_count = 0
    count = 0
    while not stop.is_set():
        time.sleep(1)
        elapsed = time.time() - start
        if elapsed > DURATION:
            stop.set()
            break
        rate = count - last_count
        last_count = count
        sys.stdout.write(f"\r[Running] {int(elapsed)}s | Rate: {rate} req/s | Target: {TARGET_RATE} req/s")
        sys.stdout.flush()


print(f"=== Incident 001: Redis CPU Stress ===")
print(f"Target: {REDIS_HOST}:6379 | Rate: {TARGET_RATE} req/s | Duration: {DURATION}s")
print("")

num_workers = max(1, TARGET_RATE // 500)
threads = []
for _ in range(num_workers):
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    threads.append(t)

try:
    monitor()
except KeyboardInterrupt:
    stop.set()

print("\n\nDone. Redis CPU stress test finished.")
