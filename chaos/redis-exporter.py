#!/usr/bin/env python3
"""
Redis metrics exporter for Prometheus.
Exposes queue length and operation counters.
"""
import redis
import time
from http.server import HTTPServer, BaseHTTPRequestHandler

REDIS_HOST = "redis"
r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/metrics":
            queue_len = r.llen("orders:pending")
            total_keys = len(r.keys("*"))
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(
                f"# HELP redis_queue_length Number of pending orders in queue\n"
                f"# TYPE redis_queue_length gauge\n"
                f"redis_queue_length {queue_len}\n"
                f"# HELP redis_total_keys Total keys in Redis\n"
                f"# TYPE redis_total_keys gauge\n"
                f"redis_total_keys {total_keys}\n".encode()
            )
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 9121), MetricsHandler)
    print("Redis exporter on :9121")
    server.serve_forever()
