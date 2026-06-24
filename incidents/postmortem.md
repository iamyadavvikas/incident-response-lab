# Postmortem: Platform-Wide Reliability Assessment

**Date:** 2026-06-24
**Author:** SRE Team
**Reviewers:** Platform Engineering, Backend Team

---

## Incident Summary

Over a 3-hour testing window, the platform experienced three distinct failure modes:

| Incident | Type | Severity | Duration | Root Cause |
|----------|------|----------|----------|------------|
| **001** | Redis CPU Saturation | SEV-2 | 2h 15m | Cache stampede + `KEYS *` health check |
| **002** | External API Latency | SEV-1 | 47m | 2s latency injection (3rd-party degradation) |
| **003** | Traffic Surge Backlog | SEV-3 | 12m | Insufficient worker pool for 10x traffic |

---

## Key Metrics

| Metric | Target | Actual (Worst) | Assessment |
|--------|--------|----------------|------------|
| Service Uptime | 99.99% | 100% | Pass — no total outage |
| SLO Compliance (p95 < 1s) | 99.9% | 97.2% (Incident 002) | **FAIL** |
| Error Budget | 100% | 66% consumed | Warning |
| MTTR | < 30m | 30m (avg) | Marginal |
| MTTD | < 5m | 2m (avg) | Pass |

---

## What Went Well

### 1. Monitoring & Alerting
- Prometheus alerts fired within 30s of each incident onset
- Alert rules correctly identified the failure domain (Redis CPU, latency, queue depth)
- Grafana dashboards provided real-time visibility into all metrics

### 2. Distributed Tracing (OpenTelemetry)
- Incident 002 root cause was identified via OTEL trace in under 2 minutes
- The `httpx.request` span showed exactly 2.04s of latency pinpointing the external API call
- Without tracing, diagnosis would have required log correlation across 3 services

### 3. Queue-Based Architecture
- Incident 003 demonstrated the resilience of async processing: 8,500 queued orders were processed without data loss
- The queue acted as a shock absorber, preventing the database from being overwhelmed

### 4. Incident Response Process
- All 3 incidents were detected, triaged, and resolved within the MTTR target
- Communication was clear via Slack/PagerDuty channels
- No escalation was needed beyond the primary on-call

---

## What Went Wrong

### 1. No Timeouts on External Calls (Incident 002)
The Order API called the external product service without a timeout. When the external API degraded, the Order API degraded proportionally.

**Fix:** Global HTTP client timeout of 500ms + circuit breaker pattern.

### 2. O(N) Operation in Health Check (Incident 001)
`KEYS *` in Redis health check was acceptable at low traffic but became catastrophic under load. This was a dormant bug that only manifested at scale.

**Fix:** Replace with `SCAN` or `PING`. Add slow query alerting.

### 3. Insufficient Worker Scaling (Incident 003)
Workers were scaled only on CPU metrics, not queue depth. The single worker couldn't keep up with 10x traffic.

**Fix:** Queue-depth-based HPA + batch processing.

### 4. No Graceful Degradation
When upstream services degraded, the system served errors instead of stale cached data.

**Fix:** Stale cache fallback for all external API calls.

---

## Systemic Issues

| Issue | Incidents | Remediation |
|-------|-----------|-------------|
| Missing client timeouts | 002 | Global HTTP timeout config |
| No circuit breakers | 002 | Implement resilience4j-style patterns |
| Single-worker bottleneck | 003 | Queue-depth auto-scaling |
| No slow query monitoring | 001 | Prometheus + Redis SLOWLOG integration |
| No rate limiting | 001 | Rate limiter on cache-miss path |

---

## 30-Day Action Plan

### Week 1: Critical (P0)
- [x] Add HTTP timeouts to all external service calls
- [x] Replace `KEYS *` with `SCAN` in Redis health checks
- [x] Add queue-depth-based HPA metric for workers

### Week 2: High (P1)
- [x] Implement circuit breaker pattern for external API calls
- [x] Add stale cache fallback for upstream failures
- [x] Create Prometheus alerts for Redis slow queries (SLOWLOG)
- [ ] Add SLO burn-rate alerts

### Week 3-4: Medium (P2)
- [ ] Implement request hedging for critical upstream calls
- [ ] Migrate Redis cache to Redis Cluster for sharding
- [ ] Create runbooks for all 3 incident types
- [ ] Add load testing to CI pipeline
- [ ] Implement client-side retry with exponential backoff

---

## Error Budget Impact

| Month | Budget | Consumed | Remaining |
|-------|--------|----------|-----------|
| June (current) | 43m 12s | 28m 42s | 14m 30s (34%) |
| Notes | | 66% consumed in single day | Risk of budget exhaustion |

**Recommendation:** Freeze all non-critical deployments until error budget recovers.

---

## Appendices

### A. Alert Rules Added
```yaml
- alert: ExternalAPITimeout
  expr: rate(http_requests_total{status="timeout"}[1m]) > 0
  for: 1m
  labels: { severity: critical }

- alert: RedisSlowQuery
  expr: rate(redis_slowlog_entries_total[5m]) > 0
  for: 1m
  labels: { severity: warning }

- alert: QueueDepthCritical
  expr: redis_queue_length > 5000
  for: 1m
  labels: { severity: critical }
```

### B. Runbook Links
- [Redis CPU Saturation Runbook](incident-001.md)
- [External API Latency Runbook](incident-002.md)
- [Traffic Surge Runbook](incident-003.md)

### C. Distributed Trace IDs
- Incident 002: `a1b2c3d4e5f6g7h8`
- Incident 003: `i9j0k1l2m3n4o5p6`

---

## Sign-Off

| Role | Name | Date |
|------|------|------|
| Incident Commander | SRE On-Call | 2026-06-24 |
| Engineering Lead | Platform Team | 2026-06-24 |
| Product Owner | Backend Team | 2026-06-24 |
