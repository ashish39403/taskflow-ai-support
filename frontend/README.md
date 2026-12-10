# Taskflow frontend

React, Vite, TypeScript, TanStack Query, and Cognito dashboard for the Taskflow support API.

## Run

From the repository root, copy `frontend/.env.example` to `frontend/.env` and set the public Cognito region, user pool ID, and **secretless browser app client ID**. Set `VITE_API_BASE_URL` to the FastAPI `/api/v1` URL. Run `rtk npm install --prefix frontend`, then `rtk npm run dev --prefix frontend`.

The API service uses the real backend when `VITE_USE_MOCKS=false`. Set `VITE_USE_MOCKS=true` only for UI-only development; tests also use deterministic mock data. Cognito protects browser routes, while FastAPI independently authorizes API requests.

The dashboard includes tickets, conversation history, drafts, escalations, and automation controls. Dry Run does not send automatic customer email. Live delivery is subject to backend safety gates and is not yet production-validated; see the [implementation plan](../docs/IMPLEMENTATION_PLAN.md).

Run `rtk npm run typecheck --prefix frontend`, `rtk npm run lint --prefix frontend`, `rtk npm run test --prefix frontend`, and `rtk npm run build --prefix frontend` from the repository root.
