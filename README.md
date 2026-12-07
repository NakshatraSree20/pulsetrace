# PulseTrace

PulseTrace is an API reliability and incident intelligence platform. It checks monitored endpoints, stores latency and availability observations, detects threshold and baseline anomalies, correlates signals into incidents, and provides an auditable investigation summary.

## Architecture

```text
React + TypeScript → FastAPI → PostgreSQL
                          ├── Redis → Celery monitor / analysis workers
                          └── Investigation engine (deterministic evidence summary; optional LLM-ready boundary)
```

## Technology

- **Frontend:** React 18, TypeScript 5.7, Vite 6.4, Recharts 2.15, Lucide
- **API:** Python 3.12, FastAPI 0.115, Uvicorn, Pydantic Settings
- **Data:** PostgreSQL 16, SQLAlchemy 2.0, Alembic
- **Workers:** Redis 7, Celery 5.4, Kombu
- **Security and delivery:** JWT, Passlib/bcrypt, HTTPX, Docker Compose, Nginx

## What makes this implementation distinct

PulseTrace links bounded health-check evidence to rolling latency detection, service/signal incident correlation, recovery events, and an evidence-based investigation path. Its optional LLM narrative has a deterministic fallback and does not claim root-cause certainty. This describes the project's implementation; it is not a claim that no comparable products exist.

## Captured demo result

At the refreshed local capture, the dashboard showed **1 monitored service**, **100% availability across the latest 50 checks**, **941.5 ms average response time**, **0 active incidents**, and a populated response-time history chart. These are demo observations rather than service-level guarantees.

## Run locally

1. Copy `.env.example` to `.env` and set a unique `JWT_SECRET` of at least 32 characters. A random temporary key is generated if none is set, so local sessions will be invalidated when the API restarts.
2. Run `docker compose up --build`.
3. Open http://localhost:5173. API docs: http://localhost:8000/docs.

The seeded demo account is `operator@example.com` / `PulseTrace-Demo-2026!`. Change or disable the demo account before exposing any deployment. New users can also register from the sign-in screen.

## Verify

Backend: `cd backend; python -m pytest`

Frontend: `cd frontend; npm ci; npm run build`

## Production notes

The API and frontend containers have health checks; Compose waits for PostgreSQL, Redis, and API readiness before starting dependent services. The frontend uses a same-origin API proxy by default; set `VITE_API_URL` and `FRONTEND_ORIGINS` when hosting them on separate domains. Compose applies the Alembic migration before the API starts. For multi-replica deployments, run the migration once as a release job and set `RUN_MIGRATIONS=false` on API replicas.

Use managed PostgreSQL and Redis, TLS, unique secrets, and a deployment-specific CORS policy in production. Alert events are persisted; external email/webhook delivery is not implemented. The investigation layer can call OpenAI when `OPENAI_API_KEY` is configured; otherwise, it returns a deterministic evidence summary. Either path falls back to telemetry-based output when the provider is unavailable and does not claim causal certainty. The console times out stalled API requests and shows a reload recovery screen for unexpected rendering errors. These safeguards reduce failure impact but cannot guarantee that software will never crash.

## Capabilities

- JWT authentication and user-scoped services
- HTTP(S) service registration and manual or scheduled health checks
- Latency, status, availability and error-rate metrics
- Rolling-baseline anomaly detection
- Alert rules and alert event records
- Incident lifecycle, signal correlation and immutable event timeline
- Evidence-based investigation reports
- PostgreSQL persistence, Redis/Celery processing and Docker Compose

## Project handoff

- [Detailed project walkthrough (PowerPoint)](docs/PulseTrace_Detailed_Project_Overview.pptx)
- [Detailed documentation (Markdown)](docs/PROJECT_DOCUMENTATION.md)
- [Formatted documentation (Word)](docs/PROJECT_DOCUMENTATION.docx)

Structured API error details are normalized to readable text in the console. The walkthrough and documentation include the observed demo metrics, architecture, implementation choices, verification record, and deployment boundaries.
