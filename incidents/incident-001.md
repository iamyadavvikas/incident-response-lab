# Incident 001: Redis CPU Saturation Under Load

**Date:** 2026-06-24
**Severity:** SEV-2 (Degraded Performance)
**Duration:** 2h 15m (14:32 UTC — 16:47 UTC)
**Services Affected:** Order API, Order Worker

---

## Summary

At 14:32 UTC, the Order API began returning increased p99 latency (from 50ms baseline to 2.4s). The Redis instance backing the API cache and order queue was observed running at 100% CPU. The root cause was a sustained load of 10k req/sec of cache-miss operations, combined with multiple `KEYS *` calls from a misconfigured health check.

---

## Detection

| Method | Time | Detail |
|--------|------|--------|
| Prometheus Alert | 14:33 | `HighRedisCPULoad` fired: Redis CPU > 80% for 30s |
| Grafana Dashboard | 14:34 | Redis CPU chart showed sustained 100% utilization |
| Customer Report | 14:38 | Internal ticket: "Order creation is timing out" |

---

## Timeline

| Time | Event |
|------|-------|
| 14:32 | Load test begins against `/products` endpoint (10k req/s) |
| 14:33 | Prometheus fires `HighRedisCPULoad` alert |
| 14:34 | On-call engineer acknowledges alert |
| 14:36 | Engineer connects to Redis via `redis-cli`; `INFO CPU` shows 99% sys + user |
| 14:38 | `SLOWLOG GET 10` reveals repeated `KEYS *` commands from health check probe |
| 14:40 | Disabled the `KEYS *` health check; CPU drops to 60% but still elevated |
| 14:45 | `CLIENT LIST` shows 200+ connections; many in `MONITOR` mode from debug session |
| 14:48 | Killed idle monitor connections; CPU drops to 35% |
| 14:52 | Implemented rate limiting on cache-miss operations; CPU stabilizes at 20% |
| 15:00 | API latency returns to baseline (< 100ms) |
| 15:30 | Root cause analysis begins |
| 16:47 | Postmortem drafted, incident closed |

---

## Root Cause Analysis

### Primary Cause: Cache Stampede + KEYS *

The application health check was calling `KEYS *` on the Redis instance every 5 seconds. Under normal load (< 500 req/s), this completed in 5-10ms. At 10k req/s, the Redis event loop became saturated:

1. Cache misses from `/products` triggered ~8k `SET` operations/s
2. Each `SET` caused a bgsave trigger (copy-on-write fork)
3. The `KEYS *` command (O(N) where N = number of keys) blocked the event loop for 200-500ms
4. Queue depth grew from 0 to 5,000+ pending orders
5. Worker processes backlogged, consuming additional Redis connections

### Contributing Factors

| Factor | Impact |
|--------|--------|
| No rate limiting on cache-miss path | 8k SET/s during peak |
| KEYS * in health check | 200-500ms event loop block every 5s |
| No Redis slow query monitoring | "KEYS *" was not flagged until incident |
| Overly permissive connection pool | 200+ connections, some stale |

---

## Resolution

1. **Immediate (14:40):** Removed `KEYS *` from health check; replaced with `PING`
2. **Immediate (14:48):** Killed idle `MONITOR` connections from debug session
3. **Short-term (15:00):** Added circuit breaker to cache-miss path (max 100 concurrent SET operations)
4. **Long-term:** Replaced Redis cache with Redis Cluster to shard load across 3 nodes

---

## Metrics

| Metric | Before | During | After |
|--------|--------|--------|-------|
| Redis CPU | 12% | 99.8% | 18% |
| API p99 Latency | 52ms | 2.4s | 78ms |
| Queue Depth | 0 | 5,234 | 0 |
| Error Rate | 0.1% | 12.4% | 0.2% |
| Throughput | 450 req/s | 3,200 req/s | 480 req/s |

---

## Action Items

| Action | Owner | Priority | Status |
|--------|-------|----------|--------|
| Replace `KEYS *` with `SCAN` in health check | Platform Team | P0 | Done |
| Add slow query threshold alert (Redis) | Platform Team | P1 | Done |
| Implement circuit breaker on cache-miss path | Backend Team | P1 | Done |
| Add Redis CPU saturation runbook | SRE Team | P2 | In Progress |
| Migrate to Redis Cluster for prod workloads | Platform Team | P2 | Planned |

---

## Lessons Learned

1. **Health checks can kill performance.** An O(N) Redis command in a health check was invisible for months because it only caused issues under load.
2. **Slow query monitoring is essential.** Redis SLOWLOG should be scraped by Prometheus and alerted on.
3. **Connection hygiene matters.** Monitor-mode connections from debugging sessions leaked into production. Always use `--no-monitor` flags in production debugging.

---

## Appendices

- Prometheus query: `rate(redis_cpu_sys_seconds_total[1m]) + rate(redis_cpu_user_seconds_total[1m])`
- Grafana dashboard: Incident Response Dashboard → Redis CPU panel
- Related PR: [#187] - Add health check schema validation
