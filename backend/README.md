# Hidden Dot Autonomous Workflow Backend

A fully local, offline Flask + SQLite autonomous procurement workflow backend for the fictional Hidden Dot Pvt Ltd.

## Run the connected app

Build the frontend once, then start the backend. Flask serves the built UI and REST API from the same origin at `http://127.0.0.1:5000`.

```powershell
cd "D:\HIDDEN DOT\frontend"
npm install
npm run build

cd "D:\HIDDEN DOT\backend"
& "D:\HIDDEN DOT\.venv\Scripts\python.exe" app.py
```

Open `http://127.0.0.1:5000`. The frontend calls `/api` on the same origin, so no separate CORS setup is needed.

For frontend development with hot reload, run `npm run dev` from `frontend`; Vite proxies `/api` to the Flask server at `http://127.0.0.1:5000`.

Optional Ollama is not required. Set `use_ollama: true` in a request to attempt local Ollama extraction; deterministic fallback is always available.

## Run demo

```powershell
python scripts/demo.py
```

## Run tests

```powershell
python -m pytest -q
```

## Main endpoints

- `GET /api/health`
- `GET /api/dashboard/summary`
- `POST /api/requests`
- `POST /api/requests/email`
- `POST /api/requests/bulk-import`
- `POST /api/requests/{id}/analyse`
- `POST /api/requests/{id}/validate`
- `POST /api/requests/{id}/generate-workflow`
- `GET /api/workflows/{id}`
- `POST /api/workflows/{id}/execute`
- `POST /api/workflows/{id}/simulate`
- `GET /api/approvals/pending`
- `POST /api/approvals/{id}/approve`
- `POST /api/approvals/{id}/reject`
- `POST /api/approvals/{id}/request-changes`
- `GET /api/analytics/process-mining`
- `GET /api/analytics/bottlenecks`
- `GET /api/analytics/improvements`
- `GET /api/audit/{workflow_id}`

Approval endpoints require `X-User-Name` and `X-User-Role` headers. The name must match the assigned approver. All consequential purchase steps remain blocked until every required approval is persisted as `approved`.

## Example request

```json
{
  "text": "We need 15 laptops for the AI and ML department. Estimated cost is Rs. 9,00,000.",
  "requester": "Tara Joshi",
  "department": "IT & AI"
}
```

## Example approval

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:5000/api/approvals/APR-ID/approve" `
  -Headers @{"X-User-Name"="Neha Kapoor"; "X-User-Role"="finance"} `
  -ContentType "application/json" `
  -Body '{"comments":"Approved under controlled simulation"}'
```

The SQLite database is created at `backend/data/meridian.db`. Fictional seed files are under `backend/data/org`, `backend/data/policies`, `backend/data/requests`, and `backend/data/history`.

## Public read-only demo on Render

The repository-root `render.yaml` defines a single Render web service that builds the frontend and serves it with Flask. `PUBLIC_READ_ONLY=true` blocks every write method at the application boundary; the UI also disables submission, approval, and execution controls. All seeded company and workflow data is fictional.

To publish:

1. Push this project to a Git repository you control.
2. In Render, create a **Blueprint** and connect that repository.
3. Accept the `hidden-dot-demo` service defined in `render.yaml` and deploy it.
4. Open the public `onrender.com` URL Render assigns to the service.

The final public URL is assigned by Render after deployment; this workspace is not connected to a Render account or source repository, so it cannot create that URL directly. The configured database path uses ephemeral storage and is reseeded at service startup.
