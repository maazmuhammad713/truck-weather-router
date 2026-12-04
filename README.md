# Truck Weather Router

Plans truck routes and recommends the safest one, using the weather forecast for the hour the
truck will actually reach each part of the trip.

**Live:** [haul-weather-router.vercel.app](https://haul-weather-router.vercel.app) ·
API docs: [truck-weather-router-api.onrender.com/api/docs/](https://truck-weather-router-api.onrender.com/api/docs/)

> The API runs on a free instance that sleeps when idle. The first request after a quiet spell
> takes 30–50 seconds while it starts.

## What it does

1. **Input:** an origin, a destination, a departure time and the load in pounds.
2. **Routes:** finds three distinct truck routes. It uses OpenRouteService's heavy-goods
   profile and, when the provider returns too few routes, adds routes forced through detour
   points to either side. It shows fewer only when there is no other road to take.
3. **Checkpoints:** places a checkpoint every 10, 25 or 50 miles along each route (your
   choice), estimates when the truck gets there, and looks up the forecast for that hour.
4. **Risk levels:** rates every checkpoint Low, Moderate, High, Severe or No Travel from wind,
   rain and snow. Wind is rated more harshly for heavier loads.
   See [the risk model](docs/risk-model.md).
5. **Recommendation:** ranks the routes by miles in No Travel, then Severe, then High
   conditions, then average risk, then travel time. It says why the winner won, e.g.
   *"Fewest miles in Severe conditions: 12 mi vs 40 mi on route B."*
6. **Map:** draws the routes coloured by risk, with a popup for each checkpoint.
7. **Weather timeline:** a 0–48 hour weather heatmap of the corridor (risk, wind, rain or
   snow) with a timeline and a truck marker that moves along the selected route.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React app<br/>trip form · route map · weather timeline]
    end
    subgraph API[Django REST API]
        V[Views + serializers] --> S[Services<br/>trip planner · corridor forecaster]
        S --> D[Domain<br/>risk model · sampling · scoring · ranking]
        S --> P[Provider ports]
        P --> C[(Cache)]
    end
    UI -- JSON over HTTPS --> V
    P --> ORS[OpenRouteService<br/>routing + geocoding]
    P --> OM[Open-Meteo<br/>weather]
    P -. fallback .-> NWS[National Weather Service<br/>US weather]
```

- The **risk model, sampling, scoring and ranking** are plain Python with no Django or HTTP,
  so they're fast to test and easy to read next to the rules they implement.
- Each **provider** sits behind an interface. Swapping Open-Meteo for another source touches
  one adapter and one line of wiring.
- **No database:** every answer is computed from live forecasts, and caching is enough to
  keep it fast.

More detail: [architecture](docs/architecture.md) ·
[decision records](docs/adr/) · [implementation plan](docs/implementation-plan.md).

| | Backend (`backend/`) | Frontend (`frontend/`) |
|---|---|---|
| Stack | Python 3.14, Django 6, Django REST Framework, httpx, pydantic | React 19, TypeScript, Vite, MapLibre GL, TanStack Query, zustand |
| API contract | OpenAPI via drf-spectacular (`backend/openapi.yaml`) | Types generated from it (`src/types/api.gen.ts`) |
| Tests | pytest, respx (recorded provider responses), 100% branch coverage of `apps/` | Vitest + Testing Library |

## Running it locally

Requirements: Python 3.14, Node 22, pnpm, and a free
[OpenRouteService API key](https://openrouteservice.org/dev/#/signup). The weather services need no key.

### Backend

```powershell
cd backend
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements/dev.txt
Copy-Item .env.example .env          # then set OPENROUTESERVICE_API_KEY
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

### Production image

```powershell
docker build -t truck-weather-router-api backend
docker run --rm -p 8000:8000 `
  -e DJANGO_SECRET_KEY=change-me -e DJANGO_ALLOWED_HOSTS=localhost `
  -e DJANGO_SECURE_SSL_REDIRECT=false -e CORS_ALLOWED_ORIGINS=http://localhost:5173 `
  -e OPENROUTESERVICE_API_KEY=your-key truck-weather-router-api
```

## Configuration

Backend settings come from environment variables (`backend/.env` locally). The main ones:

| Variable | Purpose |
|---|---|
| `OPENROUTESERVICE_API_KEY` | Routing and place search (required) |
| `CORS_ALLOWED_ORIGINS` | The web app's exact origin(s), comma-separated |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | Required in production |
| `CACHE_URL` | Optional Redis URL; defaults to an in-process cache |
| `GEOCODING_COUNTRIES` | Countries place search covers (default `US,CA`) |
| `NWS_USER_AGENT` | How requests identify themselves to the National Weather Service |
| `THROTTLE_PLACES`, `THROTTLE_TRIP_PLANS`, `THROTTLE_CORRIDOR_FORECASTS` | Per-client rate limits |

The frontend reads `VITE_API_BASE_URL` (the API's address) and, optionally, `VITE_MAP_STYLE_URL`.
See `backend/.env.example` and `frontend/.env.example` for every option.

## Quality checks

| | Backend (`backend/`) | Frontend (`frontend/`) |
|---|---|---|
| Lint | `ruff check .` | `pnpm lint` |
| Format | `ruff format .` | `pnpm format` |
| Types | `mypy .` (strict) | `pnpm typecheck` |
| Tests | `pytest --cov` | `pnpm test` |

CI runs all of these on every push, and also checks the frontend's generated API types against
`openapi.yaml`. It builds the production image, runs Django's deploy checks against it and waits
for the container to report healthy.

Git hooks: `pre-commit install` (from the repository root, with the backend venv active).

### Changing the API

`backend/openapi.yaml` is the committed contract. After changing an endpoint:

```powershell
cd backend; python manage.py spectacular --file openapi.yaml
cd ../frontend; pnpm gen:api
```

A backend test fails when `openapi.yaml` is out of date, and CI fails when the generated types are.

## Deployment

- **API:** [Render](https://render.com) from `render.yaml` (Docker, free plan). Pushes that change
  `backend/` redeploy it. Set `OPENROUTESERVICE_API_KEY` and `CORS_ALLOWED_ORIGINS` when
  applying the Blueprint.
- **Web app:** [Vercel](https://vercel.com) with the root directory `frontend` and
  `VITE_API_BASE_URL` pointing at the API. Settings live in `frontend/vercel.json`.

## Data sources

Routing and geocoding: [openrouteservice](https://openrouteservice.org) (© openrouteservice.org by HeiGIT, map data © OpenStreetMap contributors).
Weather: [Open-Meteo](https://open-meteo.com) and the [US National Weather Service](https://www.weather.gov/documentation/services-web-api).
Base map: [OpenFreeMap](https://openfreemap.org), © OpenMapTiles, © OpenStreetMap contributors.
