# Incident 002: External API Latency SLO Violation

**Date:** 2026-06-24
**Severity:** SEV-1 (SLO Violation)
**Duration:** 47m (10:15 UTC — 11:02 UTC)
**Services Affected:** Order API (degraded), Product Catalog (degraded)

---

## Summary

The mock external API (3rd-party payment/pricing service) began returning responses with 2s latency at 10:15 UTC. This caused the Order API's upstream call duration to exceed the 1s SLO for all product catalog requests. The incident was detected by Prometheus latency alerting and confirmed via distributed tracing through OpenTelemetry.

---

## Detection

| Method | Time | Detail |
|--------|------|--------|
| Prometheus Alert | 10:16 | `ExternalAPIHighLatency` fired: p95 latency > 1s |
| Grafana Dashboard | 10:16 | p95 latency chart spiked from 120ms to 2.1s |
| OpenTelemetry Trace | 10:17 | Trace `GET /products` shows 2.04s in `httpx.request` span |

---

## Timeline

| Time | Event |
|------|-------|
| 10:15 | Latency injector script runs: `./chaos/latency-injector.sh 2000` |
| 10:16 | Prometheus fires `ExternalAPIHighLatency` alert |
| 10:16 | SLO dashboard shows violation window opening |
| 10:17 | Incident declared (SEV-1 — SLO breach) |
| 10:18 | On-call engineer pulls OTEL trace: external API call is the bottleneck |
| 10:20 | Engineer checks mock-external-api logs: `processing_time=2.01s` |
| 10:22 | Identifies latency injection; queries incident timeline |
| 10:25 | Applies mitigation: enabled request timeout (500ms) with circuit breaker |
| 10:30 | External API latency flapping; some requests pass, others timeout |
| 10:35 | Engages upstream team (simulated — kills injector) |
| 10:38 | `./chaos/latency-injector.sh 0` — resets latency to 0 |
| 10:40 | p95 latency starts recovering toward baseline |
| 10:45 | SLO violation window closes |
| 10:50 | All metrics back to baseline |
| 11:02 | Incident resolved, postmortem initiated |

---

## Root Cause Analysis

### Primary Cause: Upstream Dependency Degradation

A chaos engineering experiment (latency injection) was manually triggered against the mock external API. The `EXTERNAL_API_LATENCY_MS` environment variable was set to 2000, causing every request to artificially sleep for 2 seconds before responding.

While this was a simulated event, it mirrors real-world patterns:

| Real-World Equivalent | Example |
|----------------------|---------|
| 3rd-party payment gateway latency | Stripe/Braintree having an outage |
| DNS resolution delay | 2s timeout on DNS lookup |
| TLS negotiation overhead | Certificate validation delay |
| Backpressure from upstream | Downstream service is overloaded |

### Impact Analysis

- **SLO:** 99.9% of requests under 1s p95 latency
- **Compliance:** 97.2% during violation window (below target)
- **Error budget consumed:** 34% of monthly budget in 47 minutes

---

## Resolution

1. **Immediate (10:25):** Added client-side timeout of 500ms on external API calls
2. **Immediate (10:25):** Implemented circuit breaker pattern with fallback cache
3. **Short-term (10:38):** Disabled latency injection
4. **Long-term:** Add request hedging (race two upstream requests)

---

## Metrics

| Metric | Baseline | During | After |
|--------|----------|--------|-------|
| External API p95 Latency | 120ms | 2.1s | 130ms |
| Order API p95 Latency | 150ms | 2.4s | 160ms |
| Error Rate | 0.1% | 8.3% | 0.1% |
| SLO Compliance | 99.92% | 97.2% | 99.91% |
| Cache Hit Rate | 45% | 72% (stale) | 48% |

---

## Action Items

| Action | Owner | Priority | Status |
|--------|-------|----------|--------|
| Add client-side timeout (500ms) to all external HTTP calls | Backend Team | P0 | Done |
| Implement circuit breaker pattern | Backend Team | P1 | Done |
| Add stale cache fallback for external API failures | Backend Team | P1 | Done |
| Create SLO burn-rate alert for p95 latency | SRE Team | P1 | Done |
| Add request hedging for critical upstream calls | Platform Team | P2 | Planned |
| Document upstream dependency SLAs in runbook | SRE Team | P2 | In Progress |

---

## Lessons Learned

1. **Always set timeouts on external calls.** Without a timeout, a slow upstream makes your service equally slow.
2. **Distributed tracing is essential for incident response.** The OTEL trace identified the bottleneck span in seconds, not minutes.
3. **Cache fallback saves SLOs.** When upstream is degraded, serving stale data is better than serving errors.
4. **Chaos experiments need a kill switch.** The latency injector should have had an automatic timeout escape.

---

## Appendices

- OTEL Trace ID: `a1b2c3d4e5f6g7h8`
- Prometheus query: `histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{service="mock-external-api"}[1m])) by (le))`
- Grafana dashboard: Incident Response Dashboard → p95 Latency panel
