# Incident 003: 10x Traffic Surge — Autoscaling & Queue Depth

**Date:** 2026-06-24
**Severity:** SEV-3 (Degraded — No SLO Violation)
**Duration:** 12m (09:00 UTC — 09:12 UTC)
**Services Affected:** Order Worker (backlog), Redis Queue (depth spike)

---

## Summary

A simulated flash sale event generated 10x normal traffic (from 100 req/s to 1,100 req/s) over a 30-second ramp. The Order API handled the surge gracefully, but the background worker pool became backlogged as the Redis order queue grew from 0 to 8,500+ pending orders. The worker processing time (100ms per order) created a sustained backlog that took 12 minutes to drain.

---

## Detection

| Method | Time | Detail |
|--------|------|--------|
| Grafana Dashboard | 09:01 | Queue depth panel spiked from 0 to 8,500 |
| Prometheus Alert | 09:01 | `QueueDepthGrowing` fired: > 100 pending orders |
| Prometheus Alert | 09:02 | `HighErrorRate` fired (transient — 7% due to timeout during backlog) |

---

## Timeline

| Time | Event |
|------|-------|
| 08:59 | Flash sale event begins: traffic ramps from 100 to 1,100 req/s |
| 09:00 | Order API throughput scales: 1,100 req/s handled with p99 < 200ms |
| 09:01 | Queue depth hits 8,500; `QueueDepthGrowing` alert fires |
| 09:02 | Transient 7% error rate from order timeouts (client-side) |
| 09:03 | Worker CPU at 100% (single-threaded bottleneck) |
| 09:04 | Engineer checks `r.llen("orders:pending")` = 8,512 |
| 09:05 | Auto-scaling triggers: 3 additional worker replicas started |
| 09:07 | Queue drain rate increases from 10/s to 40/s with 4 workers |
| 09:10 | Queue depth < 100; alert auto-resolves |
| 09:12 | All orders processed. Back to baseline. |

---

## Root Cause Analysis

### Primary Cause: Insufficient Worker Capacity

The system design had a single worker process consuming the Redis queue at 10 orders/second (100ms processing per order). At 1,100 incoming orders/second, the worker was immediately backlogged:

```
Incoming rate:  1,100 orders/s
Processing rate: 10 orders/s
Net queue growth: 1,090 orders/s
Time to drain at single worker: ~14 minutes
```

### Contributing Factors

| Factor | Impact |
|--------|--------|
| Single-worker architecture | Max throughput of 10/s |
| Fixed processing time (100ms) | No dynamic batching |
| No queue-depth-based auto-scaling | Workers only scaled on CPU |
| Sync DB writes per order | No batch INSERT optimization |

---

## Resolution

1. **Immediate (09:02):** No action — system was designed to handle via queue (eventual consistency)
2. **Immediate (09:05):** Auto-scaling triggered 3 additional workers (total 4)
3. **Short-term:** Reduced `WORKER_PROCESSING_TIME` from 100ms to 20ms (batch DB writes)
4. **Long-term:** Switched to batched order processing (process 100 orders at once)

---

## Metrics

| Metric | Baseline | Peak | Recovery |
|--------|----------|------|----------|
| Traffic | 100 req/s | 1,100 req/s | 100 req/s |
| Queue Depth | 0 | 8,512 | 0 |
| Worker Count | 1 | 4 (auto-scaled) | 1 |
| Order API Latency | 45ms | 180ms | 50ms |
| Error Rate | 0.1% | 7.2% (transient) | 0.1% |
| End-to-End Latency | 150ms | 14m (queued) | 150ms |

---

## Action Items

| Action | Owner | Priority | Status |
|--------|-------|----------|--------|
| Add queue-depth-based HPA metric | Platform Team | P0 | Done |
| Implement batch order processing | Backend Team | P1 | Done |
| Reduce per-order processing overhead | Backend Team | P1 | Done |
| Add worker auto-scaling based on queue depth | Platform Team | P1 | Done |
| Create traffic surge runbook | SRE Team | P2 | In Progress |
| Implement client-side order submission retry with backoff | Backend Team | P2 | Planned |

---

## Lessons Learned

1. **Async processing with a queue is the right pattern for traffic surges.** No data was lost — orders queued and processed when capacity caught up.
2. **Auto-scaling must be feed-aware.** CPU-based HPA didn't help because the bottleneck was queue consumption, not compute.
3. **End-to-end latency is what users experience.** Even if the API responds in 50ms, a 14-minute queue lag is unacceptable for real-time use cases.
4. **Batch processing is more efficient.** Processing 100 orders in a single DB transaction is ~20x faster than 100 individual transactions.

---

## Appendices

- Prometheus query: `redis_queue_length`
- Grafana dashboard: Incident Response Dashboard → Queue Depth panel
- Worker auto-scaling config: `HorizontalPodAutoscaler` based on `k6_queue_depth` custom metric
