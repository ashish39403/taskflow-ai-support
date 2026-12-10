# Taskflow Support Automation

Internal support workbench for Gmail intake, ticket routing, grounded AI drafts, human escalation, and controlled email delivery. Live Mode has not passed the controlled delivery and production readiness gates in [the M9 readiness report](docs/M9_READINESS_REPORT.md).

## Local setup

Requirements: Python and `uv`, Node.js and npm, a PostgreSQL database, and configured provider accounts. Copy `.env.example` to `.env` and `frontend/.env.example` to `frontend/.env`, then supply your own values. The browser uses a Cognito app client **without a client secret**. Keep backend credentials out of `VITE_*` variables.

From the repository root, apply migrations using the direct database URL:

```powershell
rtk uv sync
rtk uv run alembic upgrade head
```

Run the API, frontend, and combined Gmail poller/worker in separate terminals:

```powershell
rtk uv run uvicorn backend.app.main:app --reload --port 8000
rtk npm install --prefix frontend
rtk npm run dev --prefix frontend
rtk uv run python -m backend.app.runtime_runner
```

Start each long-running command in its own terminal. Gmail polling defaults to 10 seconds. Dry Run records eligible drafts without sending automatic email; keep it selected until controlled Live delivery is reviewed.

## Checks

```powershell
rtk uv run pytest -q
rtk uv run ruff check backend tests
rtk npm run typecheck --prefix frontend
rtk npm run lint --prefix frontend
rtk npm run test --prefix frontend
rtk npm run build --prefix frontend
```

See the [product and architecture documents](docs/) and [frontend guide](frontend/README.md). Local `.env` files and Gmail OAuth artifacts are ignored by Git. Before publishing, rotate any credentials previously exposed in copies, logs, or shared snippets, and review the staged files for secrets.
