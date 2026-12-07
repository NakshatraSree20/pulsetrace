# PulseTrace — API Reliability & Incident Intelligence

> Independent project handoff. Captured from the local demo on 7 December 2026. This document describes implemented behavior and calls out known limitations; it is not a claim of production certification.

## Purpose

PulseTrace monitors HTTP(S) endpoints, keeps health and latency observations, flags abnormal behavior, groups related signals into incidents, and gives operators an evidence-linked timeline and investigation summary. React + TypeScript is the operator console; FastAPI exposes the API; PostgreSQL stores application state; Redis and Celery run scheduled checks and background processing.

## Architecture and data flow

```text
Browser (React/TypeScript) → FastAPI → PostgreSQL
                                  ├→ Redis queue → Celery worker / scheduler
                                  └→ incident and investigation engine
```

1. An authenticated operator registers a service URL and environment.
2. The API validates the target and persists the service under the signed-in owner.
3. Manual checks or scheduled Celery jobs issue bounded HTTP requests and persist status, latency, and check time.
4. Metric history is evaluated against configured alert thresholds and a rolling latency baseline.
5. Signals are fingerprinted and grouped into incidents; lifecycle changes append timeline events.
6. The UI displays service status, availability, latency, alerts, incidents, timeline, and investigation evidence.

## Technology stack

| Layer | Technology | Role |
|---|---|---|
| Web client | React 18, TypeScript 5.7, Vite 6, Recharts 2, Lucide | Responsive operator console, typed UI, production build, telemetry charting and icons |
| API | Python 3.12, FastAPI 0.115, Uvicorn, Pydantic Settings | REST endpoints, validation, readiness probes and API documentation |
| Persistence | PostgreSQL 16, SQLAlchemy 2, Alembic | Durable operational records, indexed telemetry and schema migrations |
| Background jobs | Redis 7, Celery 5.4, Kombu | Queue, periodic check schedule, retries and worker execution |
| Identity/security | JWT (`python-jose`), Passlib/bcrypt, HTTPX | Signed access tokens, password hashing and bounded HTTP monitoring |
| Packaging | Docker, Docker Compose, Nginx | Containerized local stack, readiness-gated startup, reverse proxy and static web delivery |
| Quality | Pytest 8.3, TypeScript compiler, Vite build | Engine behavior tests, type checking and frontend production bundle |

## Implemented capabilities

- JWT sign-in/registration and user-scoped service records.
- HTTP(S) health checks with request timeout, no redirects, and checks against unsafe local/private destinations.
- Scheduled worker checks with retries, database/Redis/API readiness probes, and health-ordered Compose startup.
- Availability, response latency, status codes, and error-rate telemetry.
- Rolling latency anomaly detection; the current detector requires at least five previous successful observations and uses a conservative baseline threshold.
- Configurable metric alert rules with persisted alert events and cooldown windows.
- Incident grouping by service/signal fingerprint, acknowledgment/resolution lifecycle, and append-only timeline events.
- Deterministic investigation report, with an optional OpenAI analysis boundary when configured; provider failure falls back to local evidence.
- Frontend API timeouts and a reload recovery boundary for unexpected render errors.

## Distinctive engineering contribution

PulseTrace combines four operator concerns in one evidence path: bounded endpoint monitoring, baseline-aware latency detection, service/signal fingerprint correlation, and a time-ordered incident record. Investigation summaries point back to persisted telemetry and use an explicit uncertainty boundary. This is a project-specific combination and implementation, not a claim that no comparable monitoring products exist.

The latency detector compares a check with up to 29 preceding checks, uses only successful prior samples, waits for at least five baseline samples, and flags latency above `max(2 × mean, mean + 3 × population standard deviation, 1,000 ms)`. Availability failures use a separate per-service fingerprint. Two consecutive successful checks resolve active incidents. Alert rules support availability, latency, and error-rate metrics with persisted events and a window-based cooldown.

## Local run and verification

1. Install Docker Desktop and Compose.
2. Copy `.env.example` to `.env`; set a unique `JWT_SECRET` (at least 32 characters) and review all credentials.
3. Run `docker compose up --build` from this repository.
4. Open `http://localhost:5173`; API docs are at `http://localhost:8000/docs`.
5. The seeded demo login is `operator@example.com` / `PulseTrace-Demo-2026!`. This is demo-only; replace or disable it before deployment.
6. Run backend checks with `cd backend; python -m pytest`; build frontend with `cd frontend; npm ci; npm run build`.

## Configuration and operations

Use `.env.example` as the configuration inventory. Do not commit `.env`, tokens, production endpoints, or private telemetry. Compose uses PostgreSQL and Redis health checks before dependent API/worker startup and applies Alembic migrations. For a multi-replica deployment, run migrations once as a release step and set `RUN_MIGRATIONS=false` on API replicas. Use managed PostgreSQL/Redis, TLS termination, restrictive CORS, backups, monitoring of the monitoring service, and a secret manager.

## Security and reliability boundaries

The URL guard reduces SSRF risk by accepting HTTP(S), rejecting embedded credentials, resolving addresses, and rejecting private/local targets. Network-level egress controls remain necessary because DNS can change after validation. The demo default credentials are public in this repository and must never be treated as production credentials. No software can promise zero crashes; this build uses bounded timeouts, dependency health checks, worker retries, database persistence, and user-facing recovery states to reduce failure impact. Alert events are stored; email/webhook delivery is not implemented. The investigation output is diagnostic assistance, not proof of root cause.

## Captured demo result

The refreshed local dashboard showed one monitored endpoint, 100% availability across the latest 50 checks, 941.5 ms average response time, no active incidents, and a populated history chart. The initial screenshot exposed a frontend/API field-name mismatch; the console now uses the API's `service_id` and `service_name` fields and formats structured API errors as readable text. Values describe the local demo capture, not a service-level guarantee.

## Verification record

- Backend: **5 tests passed** in the containerized project runtime.
- Frontend: `npm run build` completed with TypeScript checks and a Vite production bundle.
- Compose: PostgreSQL and Redis reported healthy; the API readiness probe passed; the corrected dashboard loaded and rendered the monitored service and response-time chart.
- Repository hygiene: the public Git tree was checked to confirm `.env`, `node_modules`, `__pycache__`, and generated build output are excluded.

Repeat locally with `docker compose run --rm --no-deps -v <absolute-path-to-backend-tests>:/tmp/tests:ro api python -m pytest -p no:cacheprovider /tmp/tests`, then `cd frontend; npm ci; npm run build`.

## Implementation summary

The project brings together a typed React console, a Python/FastAPI service, PostgreSQL persistence, and Redis/Celery background checks. Its core workflow carries endpoint observations through latency evaluation, persisted alerts, correlated incidents, timeline events, and evidence-linked investigation summaries. The local verification record covers five backend tests and a successful frontend production build.

## Deployment checklist

- Replace demo credentials and all example secrets; bind services privately behind TLS/reverse proxy.
- Set explicit allowed frontend origins and secure cookie/token handling appropriate to the deployment.
- Run migrations once; configure persistent backups and restore drills.
- Add external alert delivery and operational metrics/log aggregation if required by the target environment.
- Validate worker capacity, retention, rate limits, and endpoint ownership/authorization for the expected scale.
- Run backend tests, frontend production build, Compose startup/readiness checks, and a full incident lifecycle smoke test.

## Repository map

- `frontend/`: React + TypeScript console, Docker build, Nginx proxy.
- `backend/app/`: FastAPI routes, models, monitoring, incident engine, security and Celery worker.
- `backend/migrations/`: Alembic schema history.
- `backend/tests/`: backend unit tests.
- `docker-compose.yml`: local multi-service stack.
- `.env.example`: safe configuration template.
