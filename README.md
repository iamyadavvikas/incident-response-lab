# Incident Response & Reliability Engineering Lab

A production-grade incident response training environment designed to simulate real-world reliability failures on a microservice order-processing platform. Built for SREs, platform engineers, and backend developers to practice detection, triage, root cause analysis, and remediation — all within a fully instrumented 12-service stack on your local machine.

![Demo Page](screenshots/demo-page.png)

---

## Problem Statement

Modern distributed systems fail in predictable ways — resource saturation, upstream latency, traffic surges — but most engineers only encounter these failures in production, where the stakes are high and the blast radius is wide.

**The gap:** There is no safe, realistic, and fully observable environment where engineers can:
- Trigger real infrastructure failures (CPU spikes, latency injection, traffic floods)
- Observe the impact through production-grade monitoring (Prometheus alerts, Grafana dashboards, distributed traces)
- Practice incident response following formal SRE methodology (timelines, severity classification, RCAs, postmortems)
- Iterate on fixes without risking customer-facing systems

**What this project solves:** A portable, Docker-based microservice platform with baked-in failure modes, comprehensive observability, and documented incident scenarios — enabling engineers to build muscle memory for incident response in a low-stakes environment.

---

## Solution

The **Incident Response & Reliability Engineering Lab** provides:

- **12-service microservice platform** — Order API (FastAPI), background worker, Redis (cache + queue), PostgreSQL (orders DB), simulated 3rd-party API, OpenTelemetry collector, Prometheus + Grafana, custom exporters, load generator, and interactive demo page
- **3 engineered failure modes** — Redis CPU saturation, external API latency SLO violations, 10x traffic surge
- **Production observability** — Prometheus alert rules, Grafana dashboard (6 panels), OpenTelemetry distributed tracing, Prometheus metrics on every service
- **Chaos scripts** — 4 tools to trigger and monitor failures (`redis-cpu-stress.py`, `latency-injector.sh`, `traffic-surge.py`, `redis-exporter.py`)
- **Full incident documentation** — 3 incident reports with timeline, RCA, metrics, action items + cross-incident postmortem with 30-day action plan
- **Interactive demo page** — Live Prometheus metrics, architecture status, clickable incident triggers, event timeline

![Grafana Dashboard](screenshots/grafana-dashboard.png)

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                                                                          │
│   Browser/Demo Page (:8081)                           Client Traffic    │
│         │                                                     │          │
│         ▼                                                     ▼          │
│   ┌────────────┐     ┌───────────────────┐     ┌───────────────────┐     │
│   │  Demo Page  │     │  Order API (:8000)◄─────┤  Load Generator   │     │
│   │  index.html │     │  FastAPI + OTEL    │     │  (curl/sleep)     │     │
│   └────────────┘     └──────┬──────────┬──┘     └───────────────────┘     │
│                             │          │                                  │
│                    ┌────────▼──┐  ┌────▼────────┐                        │
│                    │  Redis    │  │  PostgreSQL  │                        │
│                    │  cache    │  │  orders DB   │                        │
│                    │  + queue  │  │              │                        │
│                    └────┬─────┘  └──────┬───────┘                        │
│                         │               │                                │
│                         ▼               ▼                                │
│                    ┌────┴─────┐   ┌─────┴────────┐                       │
│                    │  Worker   │   │  Order API   │                       │
│                    │  (:none)  │   │  (direct)    │                       │
│                    │  bg proc  │   │              │                       │
│                    └──────────┘   └──────────────┘                       │
│                                                                          │
│   ┌──────────────────┐     ┌─────────────────────┐                       │
│   │  Mock External   │     │  OTEL Collector     │                       │
│   │  API (:8001)     │     │  (:4317 gRPC)       │                       │
│   │  FastAPI + OTEL  │     │  → Prometheus (:8889)│                      │
│   └──────────────────┘     └─────────────────────┘                       │
│                                                                          │
│   ┌────────────┐  ┌──────────────────┐  ┌────────────┐                  │
│   │ Prometheus │  │  Redis Exporter  │  │ Postgres   │                  │
│   │  (:9090)   │  │  (:9121)         │  │ Exporter   │                  │
│   │ + Alerts   │  │  custom Python   │  │  (:9187)   │                  │
│   └────────────┘  └──────────────────┘  └────────────┘                  │
│        │                                                                │
│        ▼                                                                │
│   ┌──────────┐                                                          │
│   │ Grafana  │                                                          │
│   │  (:3000) │                                                          │
│   │ Dashboard│                                                          │
│   └──────────┘                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Order creation** — Client POSTs to Order API → writes to PostgreSQL → pushes order ID to Redis list `orders:pending`
2. **Background processing** — Worker blocks on `BRPOP orders:pending` → simulates processing → updates order status to `completed`
3. **Product catalog** — Order API queries Redis cache → on miss, calls Mock External API → caches result (30-60s TTL)
4. **Observability** — Every service emits OpenTelemetry traces to the collector (exported to Prometheus) + Prometheus metrics on `/metrics`
5. **Alerting** — Prometheus evaluates alert rules every 5s; alerts fire for Redis CPU > 80%, p95 latency > 1s, error rate > 5%, queue depth > 100

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Order API** | Python 3.12 + FastAPI + uvicorn | Core microservice (REST endpoints, Redis cache, Postgres persistence) |
| **Mock External API** | Python 3.12 + FastAPI | Simulated 3rd-party dependency with configurable latency/errors |
| **Worker** | Python 3.12 (background process) | Redis queue consumer, order processing simulation |
| **Database** | PostgreSQL 16 (Alpine) | Orders persistence |
| **Cache / Queue** | Redis 7 (Alpine) | Product cache (`SETEX`), job queue (`BRPOP`/`RPUSH`) |
| **Tracing** | OpenTelemetry Collector 0.110.0 | Distributed traces (FastAPI, httpx, Redis auto-instrumentation) |
| **Metrics** | Prometheus 2.53 | Time-series metrics, alert evaluation (5s scrape) |
| **Dashboards** | Grafana 11.1 | Incident Response Dashboard (6 panels) |
| **Custom Exporters** | Python (redis-exporter) | Redis queue length, total keys gauges |

---

## Screenshots

### Demo Page
Live metrics, architecture status, incident triggers, and event timeline — all driven by real Prometheus queries.

![Demo Page](screenshots/demo-page.png)

### Grafana Incident Response Dashboard
6-panel dashboard: Request Rate, Error Rate, p95 Latency, Redis CPU, Queue Depth, Active Alerts.

![Grafana Dashboard](screenshots/grafana-dashboard.png)

### Prometheus Targets
All 5 scrape targets UP — order-api, mock-external-api, prometheus, redis-exporter, postgres-exporter.

![Prometheus Targets](screenshots/prometheus-targets.png)

### Prometheus Graph
Real-time metric visualization — `rate(http_requests_total[1m])` showing request rate.

![Prometheus Graph](screenshots/prometheus-graph.png)

### Order API Documentation
Swagger UI auto-generated from FastAPI — try the endpoints directly.

![API Docs](screenshots/api-docs.png)

### Running Services
All 12 services running in Docker:

```
NAMES                                       STATUS                    PORTS
incident-response-lab-redis-exporter-1      Up 6 minutes              0.0.0.0:9121->9121/tcp
incident-response-lab-mock-external-api-1   Up 6 minutes              0.0.0.0:8001->8001/tcp
incident-response-lab-order-api-1           Up 6 minutes              0.0.0.0:8000->8000/tcp
incident-response-lab-order-worker-1        Up 19 minutes
incident-response-lab-redis-1               Up 19 minutes (healthy)   0.0.0.0:6379->6379/tcp
incident-response-lab-load-generator-1      Up 20 minutes
incident-response-lab-grafana-1             Up 20 minutes             0.0.0.0:3000->3000/tcp
incident-response-lab-postgres-exporter-1   Up 20 minutes             9187/tcp
incident-response-lab-postgres-1            Up 20 minutes (healthy)   0.0.0.0:5432->5432/tcp
incident-response-lab-prometheus-1          Up 20 minutes             0.0.0.0:9090->9090/tcp
incident-response-lab-otel-collector-1      Up 20 minutes             0.0.0.0:4317-4318->4317-4318/tcp
```

---

## Getting Started

### Prerequisites

- Docker & Docker Compose v2
- Python 3.12+ (for running chaos scripts outside Docker)
- ~4 GB free RAM

### Quick Start

```bash
# Clone the repository
git clone https://github.com/iamyadavvikas/incident-response-lab.git
cd incident-response-lab

# Start all services
docker compose up -d --build

# Verify everything is running
docker compose ps

# Open the services:
# - Demo Page:      http://localhost:8081
# - Grafana:        http://localhost:3000  (admin:admin)
# - Prometheus:     http://localhost:9090
# - Order API:      http://localhost:8000
# - Order API Docs: http://localhost:8000/docs
# - External API:   http://localhost:8001
```

### What Happens After Startup

1. PostgreSQL and Redis initialize (health checks pass in ~5s)
2. Order API and Mock External API start on ports 8000 and 8001
3. Background worker begins polling the Redis queue
4. OTEL collector starts accepting traces on port 4317
5. Prometheus begins scraping all 5 targets (5s interval)
6. Grafana provisions the Incident Response Dashboard
7. Load generator starts steady traffic (~20 req/s) to the Order API
8. Demo page on port 8081 starts fetching live metrics from Prometheus

---

## Services

### Order API (`:8000`)
Core REST API for the order processing platform.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/products` | GET | List products (Redis-cached, falls back to external API) |
| `/products/{id}` | GET | Single product (Redis-cached, falls back to external API) |
| `/orders` | POST | Create order (inserts Postgres, pushes to Redis queue) |
| `/orders` | GET | List recent orders (limit 100) |
| `/orders/{id}` | GET | Get order by ID |
| `/metrics` | GET | Prometheus metrics endpoint |

### Mock External API (`:8001`)
Simulated 3rd-party product catalog service.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/products` | GET | Returns 5 products (configurable latency via env var) |
| `/products/{id}` | GET | Single product (returns 404 for unknown IDs) |

**Environment variables for fault injection:**
- `EXTERNAL_API_LATENCY_MS` — Adds `time.sleep()` to each request (default: `0`)
- `EXTERNAL_API_ERROR_RATE` — Fraction of requests to return HTTP 500 (default: `0.0`)

### Worker (background)
Consumes orders from the Redis queue (`BRPOP orders:pending`), simulates processing, updates status to `completed` in PostgreSQL.

- `WORKER_PROCESSING_TIME` — Seconds to simulate work per order (default: `0.1`)
- If the queue grows faster than the worker drains it, queue depth increases

---

## Monitoring & Observability

### Metrics Available

| Metric | Type | Source | Description |
|--------|------|--------|-------------|
| `http_requests_total` | Counter | All services | Total HTTP requests |
| `http_request_duration_seconds_bucket` | Histogram | All services | Request latency distribution |
| `orders_created_total` | Counter | Order API | Total orders created, by status |
| `order_processing_seconds` | Histogram | Order API | Order creation latency |
| `order_queue_depth` | Gauge | Order API | Current Redis queue depth |
| `cache_hits_total` | Counter | Order API | Redis cache hits |
| `cache_misses_total` | Counter | Order API | Redis cache misses |
| `external_api_calls_total` | Counter | Order API | Calls to external API, by status |
| `external_api_latency_seconds` | Histogram | Mock External API | External API latency |
| `external_api_errors_total` | Counter | Mock External API | External API error count |
| `redis_queue_length` | Gauge | Redis Exporter | Redis queue size |
| `redis_total_keys` | Gauge | Redis Exporter | Total Redis keys |

### Prometheus Alert Rules

| Alert | Expression | Severity | Description |
|-------|-----------|----------|-------------|
| `HighRedisCPULoad` | `rate(redis_cpu_sys_seconds_total[1m]) + rate(redis_cpu_user_seconds_total[1m]) > 0.8` | critical | Redis CPU saturation (Incident 001) |
| `ExternalAPIHighLatency` | `histogram_quantile(0.95, rate(external_api_latency_seconds_bucket[1m])) > 1` | critical | External API SLO violation (Incident 002) |
| `HighErrorRate` | `rate(http_requests_total{status=~"5.."}[1m]) / rate(http_requests_total[1m]) > 0.05` | warning | Error rate exceeds 5% |
| `QueueDepthGrowing` | `redis_queue_length > 100` | warning | Queue backlog growing (Incident 003) |

### Grafana Dashboard
6 panels on the Incident Response Dashboard (`http://localhost:3000/d/incident-response`):

1. **Request Rate** — `rate(http_requests_total[1m])` — Requests per second
2. **Error Rate** — `rate(http_requests_total{status=~"5.."}[1m]) / rate(http_requests_total[1m])` — Error percentage
3. **p95 Latency** — `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[1m]))` — P95 latency in seconds
4. **Redis CPU** — `rate(redis_cpu_sys_seconds_total[1m]) + rate(redis_cpu_user_seconds_total[1m])` — Redis CPU cores
5. **Queue Depth** — `redis_queue_length` — Pending orders in queue
6. **Active Alerts** — Prometheus alert list

### Distributed Tracing (OpenTelemetry)
Every service is instrumented with OpenTelemetry:
- `FastAPIInstrumentor` — HTTP request tracing
- `HTTPXClientInstrumentor` — Outbound HTTP call tracing
- `RedisInstrumentor` — Redis command tracing
- Custom spans for `create_order`, `list_products`, `get_product`

The OTEL collector receives spans via gRPC (`:4317`) and exports metrics to Prometheus (`:8889`).

---

## Incident Scenarios

Three documented incidents, each with a chaos script and full incident report.

### Incident 001: Redis CPU Saturation
**Severity:** SEV-2 | **Duration:** 2h 15m

**Trigger:** `redis-cpu-stress.py` floods Redis with 10k operations/sec across 10 command types (SET, GET, INCR, LPUSH, LRANGE, HSET, HGETALL, SADD, SMEMBERS, ZADD).

**Mechanism:** Cache stampede + `KEYS *` health check blocking Redis event loop.

**Impact:** p99 latency 52ms → 2.4s, queue depth 0 → 5,234, error rate 0.1% → 12.4%.

**Resolution:** Removed `KEYS *` (replaced with `PING`), killed idle `MONITOR` connections, added circuit breaker on cache-miss path.

```bash
# Trigger the incident
python3 chaos/redis-cpu-stress.py --target-rate 10000 --duration 120
```

[Full Incident Report](incidents/incident-001.md)

### Incident 002: External API Latency SLO Violation
**Severity:** SEV-1 (SLO violation) | **Duration:** 47m

**Trigger:** `latency-injector.sh` injects 2000ms latency into the Mock External API via environment variable + SIGHUP reload.

**Mechanism:** No client timeout on external API calls; Order API degraded 1:1 with upstream.

**Impact:** p95 latency 120ms → 2.1s, SLO compliance 99.92% → 97.2%, 34% of monthly error budget consumed in 47m.

**Resolution:** Added 500ms HTTP timeout, circuit breaker pattern, stale cache fallback.

```bash
# Trigger the incident
bash chaos/latency-injector.sh 2000 0.0 http://localhost:8001
```

[Full Incident Report](incidents/incident-002.md)

### Incident 003: 10x Traffic Surge
**Severity:** SEV-3 | **Duration:** 12m

**Trigger:** `traffic-surge.py` POSTs 1,100 orders/second to the Order API.

**Mechanism:** Single worker processing 10 orders/sec receiving 1,100 orders/sec; queue grew at 1,090 orders/sec.

**Impact:** Queue depth 0 → 8,512, transient 7.2% HTTP 500 rate, end-to-end latency 150ms → 14m.

**Resolution:** Auto-scaled to 4 workers (simulated), later optimized with batch processing.

```bash
# Trigger the incident
python3 chaos/traffic-surge.py --target-rate 1100 --duration 120
```

[Full Incident Report](incidents/incident-003.md)

---

## Postmortem

A cross-incident postmortem analyzes all three failures on a single timeline:

| Metric | Target | Actual | Assessment |
|--------|--------|--------|------------|
| Service Uptime | 99.99% | 100% | Pass |
| SLO (p95 < 1s) | 99.9% | 97.2% | FAIL |
| Error Budget | 100% | 66% consumed | Warning |
| MTTR | < 30m | 30m avg | Marginal |
| MTTD | < 5m | 2m avg | Pass |

**Systemic issues identified:**
1. Missing client timeouts on external calls
2. No circuit breaker pattern
3. Single-worker bottleneck
4. No slow query monitoring (Redis SLOWLOG)
5. No rate limiting on cache-miss path

**30-day action plan:** P0 items (HTTP timeouts, SCAN replacement, HPA metric) completed; P1 items (circuit breaker, stale cache fallback, slow query alerts) in progress; P2 items (request hedging, Redis Cluster, runbooks, load testing) planned.

[Full Postmortem](incidents/postmortem.md)

---

## Chaos Engineering Toolkit

| Script | Language | Purpose | Targets |
|--------|----------|---------|---------|
| `chaos/redis-cpu-stress.py` | Python | Saturates Redis CPU with multi-threaded operations | Redis (:6379) |
| `chaos/latency-injector.sh` | Bash | Injects latency/errors into Mock External API via `docker exec` | Mock External API (:8001) |
| `chaos/traffic-surge.py` | Python | Floods Order API with order POSTs | Order API (:8000) |
| `chaos/redis-exporter.py` | Python | Custom Prometheus exporter (queue length, total keys) | Redis (:6379) → Prometheus |

---

## Project Structure

```
incident-response-lab/
├── docker-compose.yml              # 11-service orchestration
├── services/
│   ├── api/                         # Order API (FastAPI)
│   │   ├── main.py                  # Endpoints, Redis cache, Postgres, OTEL, Prometheus metrics
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   ├── mock-external-api/           # Simulated 3rd-party API
│   │   ├── main.py                  # 5 products, configurable latency/error injection
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   └── worker/                      # Background order processor
│       ├── main.py                  # Redis BRPOP consumer, Postgres status updates
│       ├── Dockerfile
│       └── requirements.txt
├── config/
│   ├── prometheus/
│   │   ├── prometheus.yml           # Scrape config (5 targets, 5s interval)
│   │   └── alerts.yml               # 4 alert rules
│   ├── grafana/
│   │   ├── datasources.yaml         # Prometheus datasource
│   │   └── dashboards/
│   │       ├── dashboards.yaml      # Dashboard provisioning
│   │       └── incident-response.json  # 6-panel dashboard
│   └── otel-collector/
│       └── otel-config.yml          # OTLP receiver, Prometheus exporter
├── chaos/
│   ├── redis-cpu-stress.py          # Incident 001: Redis CPU saturation
│   ├── latency-injector.sh          # Incident 002: Latency injection
│   ├── traffic-surge.py             # Incident 003: Traffic surge
│   ├── redis-exporter.py            # Custom Prometheus exporter
│   └── Dockerfile
├── incidents/
│   ├── incident-001.md              # Redis CPU Saturation (SEV-2)
│   ├── incident-002.md              # External API Latency (SEV-1)
│   ├── incident-003.md              # Traffic Surge (SEV-3)
│   └── postmortem.md                # Cross-incident RCA + 30-day action plan
├── demo/
│   └── index.html                   # Interactive demo page with live metrics
└── screenshots/                     # Visual documentation
```

---

## Demo Page

The interactive demo page at **http://localhost:8081** provides:

- **Live architecture diagram** — Service health status (green/yellow/red badges), auto-refreshing
- **Real-time metrics** — Request rate, error rate, queue depth, cache hit ratio, Redis keys/memory, external API latency, SLO compliance ring
- **Mini sparkline charts** — 40-data-point rolling history for each metric
- **Incident simulator** — Click triggers for all 3 incident types with auto-resolve after 90s, MTTR tracking, progress bar
- **Event timeline** — Color-coded log of all actions with type tags (info, warning, error, ok, action)
- **Quick links** — One-click access to Grafana, Prometheus, Order API Swagger, External API Swagger

---

## Interview Talking Points

### For SRE Roles
- **Incident response methodology:** Formal severity classification, timeline reconstruction, blameless postmortem, error budget analysis
- **Monitoring philosophy:** Four golden signals (latency, traffic, errors, saturation), SLO-based alerting, burn-rate awareness
- **Chaos engineering:** Safe failure injection in a controlled environment, observability-driven debugging
- **Resilience patterns:** Circuit breaker, stale cache fallback, queue-based load leveling, rate limiting

### For Platform Engineering Roles
- **Observability stack:** Prometheus + Grafana + OpenTelemetry integration from scratch
- **Custom instrumentation:** Prometheus histogram/counter/gauge patterns, FastAPI instrumentator, Redis auto-instrumentation
- **Multi-language instrumentation:** Python (FastAPI, worker), Go-ready collector (OTEL)
- **Infrastructure as code:** Docker Compose for full stack, Grafana provisioning, Prometheus file-based service discovery

### For Backend Engineering Roles
- **Architecture patterns:** Queue-based async processing, cache-aside pattern, external service abstraction
- **Failure modes:** Cache stampede, upstream degradation propagation, worker pool exhaustion
- **Performance optimization:** Connection pooling, query optimization, batching, connection hygiene
- **Tracing:** Distributed context propagation, span attributes, trace-to-metrics correlation

---

## License

MIT
