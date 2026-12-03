# Truck Weather Router

Plans truck routes and ranks them by forecast weather risk, load weight and travel time.

- **backend/** — Django REST API: routing, weather sampling, risk scoring and route ranking.
- **frontend/** — React + TypeScript single-page app: trip form, route map and weather timeline.

## Local development

Requirements: Python 3.14, Node 22+, pnpm.

### Backend

```powershell
cd backend
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements/dev.txt
Copy-Item .env.example .env          # then fill in the values
python manage.py runserver
```

API docs: http://localhost:8000/api/docs/

### Frontend

```powershell
cd frontend
pnpm install
Copy-Item .env.example .env.local
pnpm dev
```

App: http://localhost:5173

## Quality checks

| | Backend (`backend/`) | Frontend (`frontend/`) |
|---|---|---|
| Lint | `ruff check .` | `pnpm lint` |
| Format | `ruff format .` | `pnpm format` |
| Types | `mypy .` | `pnpm typecheck` |
| Tests | `pytest --cov` | `pnpm test` |

## API contract

`backend/openapi.yaml` is the committed API schema, and `frontend/src/types/api.gen.ts` is generated from it, so the
frontend's request and response types always match the backend. After changing an endpoint:

```powershell
cd backend; python manage.py spectacular --file openapi.yaml
cd ../frontend; pnpm gen:api
```

A backend test fails when `openapi.yaml` is out of date, and CI fails when the generated types are.

Git hooks: `pre-commit install` (from the repository root, with the backend venv active).
