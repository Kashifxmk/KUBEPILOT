# KubePilot

KubePilot is a Kubernetes operations dashboard for investigating cluster health, workloads, incidents, and events. Mock mode works without a Kubernetes cluster; an optional read-only Kubernetes provider discovers live cluster resources.

## What is included

- React, TypeScript, Tailwind CSS, and Recharts dashboard.
- FastAPI API with health and dashboard endpoints.
- Mock and read-only Kubernetes providers for cluster, namespace, deployment, StatefulSet, pod, and event discovery.
- Pod phase, readiness, restart, and CrashLoopBackOff monitoring.
- A least-privilege read-only ClusterRole manifest.
- A typed SQLAlchemy schema for users, clusters, namespaces, workloads, events, incidents, logs, metrics, recommendations, executions, and audit history.
- Docker Compose services for the frontend, API, PostgreSQL, and Redis.
- Focused API tests.

The database and Redis services are provisioned for local development. Dashboard reads currently use the configured provider and do not require database or Redis connectivity; persistence, authentication, and background jobs are planned follow-up work.

## Run locally with Docker Compose

1. Copy `.env.example` to `.env`. The included credentials are for local development only.
2. Start the stack:

   ```powershell
   docker compose up --build
   ```

3. Open the dashboard at <http://localhost:5173>.
4. Open the API documentation at <http://localhost:8000/docs>.

The API health check is available at <http://localhost:8000/healthz>. Compose waits for PostgreSQL and Redis health checks before starting the API, then waits for the API before starting the frontend.

Stop the stack with `Ctrl+C`, or run `docker compose down`. To remove the local database volume as well, run `docker compose down -v`.

## Run services without Docker

Requirements: Node.js 20+ and Python 3.11+.

Start the API in one PowerShell terminal:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Start the frontend in another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Vite proxies `/api` and `/healthz` to `http://localhost:8000` during local frontend development. PostgreSQL and Redis are not required to serve mock dashboard data.

## Select a cluster provider

Mock data is the safe default. To query the current user's kubeconfig when running the API directly on your machine, set these variables before starting Uvicorn:

```powershell
$env:KUBEPILOT_CLUSTER_SOURCE = "kubernetes"
$env:KUBEPILOT_CLUSTER_NAME = "dev-cluster" # Optional display name
# Optional; defaults to the current user's kubeconfig and active context.
$env:KUBECONFIG = "$HOME\.kube\config"
$env:KUBERNETES_CONTEXT = "my-context"
uvicorn app.main:app --reload
```

In a Kubernetes deployment, the provider uses in-cluster service-account credentials when `KUBERNETES_SERVICE_HOST` is set. The containerized local Compose stack intentionally does not mount a host kubeconfig; leave it in mock mode unless you deliberately configure a secure credential mount.

The read-only permissions needed for discovery are in [deploy/rbac/kubepilot-reader.yaml](./deploy/rbac/kubepilot-reader.yaml). Create the `kubepilot` namespace before applying it:

```powershell
kubectl create namespace kubepilot
kubectl apply -f deploy/rbac/kubepilot-reader.yaml
```

The ClusterRole can list and get nodes, namespaces, pods, events, deployments, and StatefulSets, and can get pod logs. It does not grant write access or access to Kubernetes Secrets. For an in-cluster deployment, configure the workload to use the `kubepilot-reader` ServiceAccount.

## Metrics and incident findings

Live CPU and memory metrics are collected from Prometheus when `PROMETHEUS_URL` is configured. The collector queries the Prometheus range API for the preceding 24 hours, samples every two hours, and uses `PROMETHEUS_TIMEOUT_SECONDS` (default 5 seconds). The current queries expect node-exporter metrics `node_cpu_seconds_total` and `node_memory_MemAvailable_bytes` / `node_memory_MemTotal_bytes`. Point the URL at a Prometheus endpoint scoped to the selected cluster; a shared multi-cluster server can otherwise aggregate unrelated nodes. Set `PROMETHEUS_BEARER_TOKEN` through a protected environment/secret when the endpoint requires bearer authentication. Metrics report `not_configured` or `unavailable` explicitly and never fall back to mock measurements.

In live mode, rule findings are evaluated from the discovered resources and current metrics on each dashboard request. The initial rules flag unavailable workload replicas, failed or CrashLoopBackOff pods, pods pending for at least 5 minutes, at least 5 restarts, CPU at or above 80% (critical at 95%), and memory at or above 85% (critical at 95%). Recent Kubernetes Warning events (30-minute correlation window) are attached to matching pod/workload findings; selected event reasons can also produce a finding. These findings are transient and are not an incident history; persistence and lifecycle management remain future work.

## Validation

Run backend tests from the repository root:

```powershell
cd backend
python -m pytest
```

Build the frontend:

```powershell
cd frontend
npm run build
```

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/healthz` | Liveness check |
| `GET` | `/api/v1/dashboard` | Cluster summary, metrics when available, workloads, pod findings, incidents, and events |
| `GET` | `/api/v1/dashboard/resources` | Discovered cluster, namespaces, workloads, pods, and events |
| `GET` | `/api/v1/dashboard/incidents/{incident_id}/investigation` | Local incident evidence; AI provider is optional and disabled by default |
| `GET` | `/api/v1/dashboard/incidents/{incident_id}/logs` | On-demand, bounded logs for incident-related pods |

The dashboard API response is validated with Pydantic schemas under `backend/app/schemas`. The Kubernetes adapter only invokes Kubernetes list operations. If cluster access fails, the API returns HTTP 503 with a generic connection/RBAC message; it does not fall back to mock data. Configure `KUBEPILOT_CLUSTER_SOURCE=mock` explicitly when you want mock data.

`GET /api/v1/dashboard/incidents/{incident_id}/investigation` returns evidence collected locally for a selected incident, including matching workload, pod, event, and cluster-wide metric observations. No AI provider is enabled by default, so the endpoint reports an evidence-only result and does not send cluster data to an external service. Its provider interface is backend-neutral.

Logs are fetched only after a user requests them for an incident, and only for its related pods. Kubernetes log requests are read-only, limited to the last 100 lines from the preceding 15 minutes, 20,000 bytes per container, at most three pods and two containers per pod, with an 80,000-character total response cap. The read-only ClusterRole grants only `get` on the `pods/log` subresource; mock mode reports logs unavailable instead of creating fake log content. Logs are returned in the API/UI response and are not persisted or sent to an AI service.

Without a configured and healthy Prometheus endpoint, CPU and memory utilization remain unavailable in live mode: the Kubernetes core API does not provide usage metrics. The dashboard shows an unavailable state instead of presenting mock or resource-request values as measurements.

## Data model

SQLAlchemy models are defined in `backend/app/db/models.py`. Foreign keys connect cluster-scoped records to clusters and namespaces, and remediation execution records track approval and execution actors. Models define the initial schema only; migrations and database-backed repositories will be introduced with persistence work.

## Project layout

```text
backend/
  app/
    api/                 Versioned HTTP routes
    core/                Application settings
    db/                  SQLAlchemy base and domain models
    schemas/             API response contracts
    services/            Provider interface, mock data, Kubernetes adapter
  tests/
frontend/
  src/                   React dashboard, pod monitoring, styles, and API types
deploy/rbac/             Read-only Kubernetes ServiceAccount and ClusterRole
docker-compose.yml       Local frontend/API/PostgreSQL/Redis stack
```

## Security and phase boundaries

- Mock mode remains the default; live mode only performs resource discovery and pod monitoring.
- No remediation action is executed. Future remediation endpoints must require explicit approval and produce audit records.
- Never place kubeconfigs, Kubernetes tokens, Gemini API keys, or production credentials in `.env.example` or source control.
- Authentication/RBAC for application users, Prometheus/Loki ingestion, AI-assisted investigation, migrations, and Helm packaging remain future work.
