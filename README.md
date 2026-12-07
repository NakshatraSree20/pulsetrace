# PulseTrace

PulseTrace is an API reliability and incident intelligence platform. It checks monitored endpoints, stores latency and availability observations, detects threshold and baseline anomalies, correlates signals into incidents, and provides an auditable investigation summary.

## Technology stack

> **React + TypeScript · FastAPI · PostgreSQL · Redis + Celery**

![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript 5.7](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)
![FastAPI 0.115](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis 7](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![Celery 5.4](https://img.shields.io/badge/Celery-5.4-37814A)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

**Frontend:** Vite 6.4, Recharts 2.15 and Lucide · **API:** Uvicorn and Pydantic Settings · **Data:** SQLAlchemy 2.0 and Alembic · **Security:** JWT and Passlib/bcrypt · **Delivery:** Nginx

## Architecture

```text
React + TypeScript → FastAPI → PostgreSQL
                          ├── Redis → Celery monitor / analysis workers
                          └── Investigation engine (deterministic evidence summary; optional LLM-ready boundary)
```

## What makes this implementation distinct

PulseTrace links bounded health-check evidence to rolling latency detection, service/signal incident correlation, recovery events, and an evidence-based investigation path. Its optional LLM narrative has a deterministic fallback and does not claim root-cause certainty. This describes the project's implementation; it is not a claim that no comparable products exist.

## Results

The supplied screenshots show **1 monitored service**, **100% availability across the latest 50 checks**, **923.1 ms average response time**, and **0 active incidents** on the overview. The service table separately shows `https://httpbin.org/status/200` as operational at **907 ms** and **100% availability**. These are readings from different views and capture moments. The overview chart is blank and displays a raw `[object Object]` banner; the login image shows an expired access token. They document the current demo UI and readings, not a production guarantee. All supplied PulseTrace images are in [`docs/screenshots/`](docs/screenshots/).

![PulseTrace overview result screenshot](docs/screenshots/02-overview-results.png)

![PulseTrace service health screenshot](docs/screenshots/03-service-health.png)

<details>
<summary>View the remaining PulseTrace screenshots</summary>

![Incident history](docs/screenshots/04-incidents.png)

![Alert rules](docs/screenshots/05-alerts.png)

![Settings and session](docs/screenshots/06-settings.png)

![API health and authentication documentation](docs/screenshots/07-swagger-health-auth.png)

![API services and metrics documentation](docs/screenshots/08-swagger-services-metrics.png)

![API schema documentation](docs/screenshots/09-swagger-schemas.png)

![Expired login session](docs/screenshots/01-login-session-expired.png)

</details>

## Run locally

1. Copy `.env.example` to `.env` and set a unique `JWT_SECRET` of at least 32 characters. A random temporary key is generated if none is set, so local sessions will be invalidated when the API restarts.
2. Run `docker compose up --build`.
3. Open http://localhost:5173. API docs: http://localhost:8000/docs.

The seeded demo account is `operator@example.com` / `PulseTrace-Demo-2026!`. Change or disable the demo account before exposing any deployment. New users can also register from the sign-in screen.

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

- [Detailed project walkthrough with result screenshots (PowerPoint)](docs/PulseTrace_Detailed_Project_Overview.pptx)
- [PulseTrace result screenshots](docs/screenshots/)
- [Detailed documentation (Markdown)](docs/PROJECT_DOCUMENTATION.md)
- [Formatted documentation (Word)](docs/PROJECT_DOCUMENTATION.docx)

The walkthrough includes the supplied result photos, the technology stack near the beginning, the project outline, implementation detail, and observed limitations. The UI captures indicate a raw API error banner that should be fixed before a clean live presentation.
