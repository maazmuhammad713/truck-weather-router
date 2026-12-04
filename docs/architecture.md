# Architecture

How the system is put together and why. The risk rules themselves are in
[risk-model.md](risk-model.md); larger decisions have their own records in [adr/](adr/).

## Overview

```mermaid
flowchart TB
    subgraph web[frontend/ · React SPA on Vercel]
        form[Trip form] --> plan[POST /trips/plan/]
        plan --> map[Route map + cards]
        plan --> corridor[POST /weather/corridor/]
        corridor --> heat[Heatmap + timeline + truck]
    end
    subgraph api[backend/ · Django REST API on Render]
        views[apps/*/api<br/>views + serializers]
        planner[trips.services.TripPlanner]
        forecaster[corridor.services.CorridorForecaster]
        domain[risk/ · trips/domain/<br/>pure Python]
        ports[integrations/ports<br/>RoutingProvider · GeocodingProvider · WeatherProvider]
        views --> planner & forecaster
        planner & forecaster --> domain
        planner & forecaster --> ports
    end
    plan & corridor --> views
    ports --> ors[openrouteservice] & om[Open-Meteo] & nws[NWS]
```

The backend is stateless: there are no models. Every response is computed from live provider
data, and caching keeps repeat work cheap ([ADR 0002](adr/0002-stateless-api.md)).

## Backend

### Layers

| Layer | Where | Responsibility | Depends on |
|---|---|---|---|
| HTTP | `apps/<feature>/api/` | Parse and validate input, call one service, serialise the result. No business rules. | services |
| Services | `apps/trips/services/`, `apps/corridor/services.py`, `apps/places/services.py` | Orchestrate one use case: fetch, compute, assemble. | domain, ports |
| Domain | `apps/risk/`, `apps/trips/domain/`, `apps/corridor/grid.py` | The rules: risk levels, checkpoint sampling, scoring, ranking, corridor grid. Plain dataclasses and functions. | `apps/core` only |
| Integrations | `apps/integrations/` | Talk to external APIs and turn their payloads into domain types at the boundary. | `apps/core` |
| Core | `apps/core/` | Shared building blocks: error types and the error envelope, HTTP client with retries, cache helper, geo maths, units, concurrency. | nothing app-specific |

Views get their services from a small `dependencies.py` per feature, and services get providers
from `apps/integrations/factory.py`. That factory is the one place that knows which concrete
providers are in use. Tests swap in fakes at the same seams.

### Planning a trip

`POST /api/v1/trips/plan/` → `TripPlanner.plan()`:

1. **Validate:** departure not in the past (one hour of grace for clock skew), not beyond the
   weather provider's forecast horizon, origin and destination at least a mile apart, load
   1–80,000 lb.
2. **Find routes:** `RouteAlternativesFinder` asks the routing provider for alternatives. If it
   returns fewer than three, it tries routes forced through detour points 15% and then 30% of
   the trip length to either side of the direct line. Candidates are rejected if they overlap an
   accepted route by more than 85% or take more than 1.6× the fastest route's time. If that leaves
   fewer than three, the most distinct of the rejected candidates are added under looser limits
   (up to 95% overlap, 2× the time). They rank on their merits, so a weak extra option is listed
   last and never recommended. Fewer than three come back only when no other road exists.
   Routing uses the gross weight (load + 35,000 lb tare) so weight-restricted roads are avoided.
3. **Sample:** `sample_route()` places checkpoints every 10, 25 or 50 miles, plus origin and
   destination, and interpolates each one's elapsed time from the route's own timings. Routes
   needing more than 100 checkpoints get a wider spacing, and the response says so.
4. **Forecast:** one batched weather call for every checkpoint of every route, covering the trip's
   time window. Each checkpoint takes the forecast hour nearest its ETA.
5. **Rate:** `RiskModel.assess()` turns each checkpoint's wind, rain and snow plus the load into a
   level and the hazards that drove it.
6. **No weather, no recommendation:** if not a single checkpoint got a forecast (say, a departure
   beyond what the remaining provider covers), the request fails with `weather_unavailable`
   rather than ranking routes on missing data.
7. **Score and rank:** `score_route()` adds up the miles at each level; each checkpoint covers half
   the gap to each neighbour, so the miles add up to the route length. `rank_routes()` and
   `recommend()` pick the winner, explain the deciding criterion and add advisories, e.g. weather
   missing for part of the route.

### The corridor forecast

`POST /api/v1/weather/corridor/` takes up to three route geometries and returns up to 48 hourly
frames of weather and risk over a grid around them:

- **Grid:** `corridor_cells()` covers a band 40 miles either side of the routes with cells on a
  fixed global lattice (0.1° to 1°). It picks the finest step that stays within 250 cells, so
  short trips get detail and long trips stay cheap. Because the lattice is global, nearby
  requests reuse the same points and hit the cache.
- **Layout:** the response is frame by frame (`levels[t][cell]`), so the timeline indexes into
  it without recomputing ([ADR 0003](adr/0003-heatmap-frames.md)).

### Providers

| Port | Adapter | Notes |
|---|---|---|
| `RoutingProvider` | `openrouteservice/routing.py` | `driving-hgv` profile through the `api.heigit.org` gateway |
| `GeocodingProvider` | `openrouteservice/geocoding.py` | Pelias search and autocomplete, limited to `GEOCODING_COUNTRIES` |
| `WeatherProvider` | `open_meteo/weather.py`, then `nws/weather.py` | See below |

Weather is assembled from small wrappers around the adapters:

```
CachedWeatherProvider            caches per point and hour for 30 min; never caches empty results
└─ FallbackWeatherProvider       Open-Meteo first; NWS for whatever it couldn't answer
   ├─ OpenMeteoWeather           batched multi-location requests; failed batches leave points empty
   └─ NwsWeather                 US only; point → grid cell (cached 7 days), one request per cell
```

If Open-Meteo says it's unavailable (rate limited or down), the fallback stops asking it for five
minutes, so requests don't wait on retries. A point that no provider can forecast stays
**unrated**: it counts towards "weather unavailable for N mi" and is left out of the average,
rather than being treated as calm. A request fails only when no weather can be fetched at all.
See [ADR 0001](adr/0001-providers.md).

All outbound calls go through `BaseHttpClient`, which provides:
- timeouts;
- retries with backoff on 429 and 5xx, honouring `Retry-After`;
- structured logs per attempt;
- a mapping from failures onto the error hierarchy.

Payloads are validated with pydantic models before anything reads them.

### Errors

Every error response has one shape:

```json
{ "error": { "code": "provider_unavailable", "message": "…", "details": { "status": 429 } } }
```

| Status | Code | When |
|---|---|---|
| 400 | `invalid_request` | A field is missing, malformed or out of range. `details` maps each field to its messages, e.g. a load of 0 or a time without a UTC offset |
| 422 | `invalid_input`, `trip_too_long` | The fields are valid but the request breaks a planning rule: departure in the past or beyond the forecast, origin and destination the same place |
| 404 | `route_not_found` | No truck route connects the points |
| 429 | `throttled` | Client rate limit exceeded |
| 502 | `provider_error` | A provider answered with something unusable |
| 503 | `provider_unavailable`, `weather_unavailable` | A provider is unavailable, or no checkpoint on any route could get a forecast. The API won't rank routes it has no weather for |

Codes such as `route_not_found` and `trip_too_long` let the frontend suggest a next step.

## Frontend

Feature-based layout. Features never import from each other; shared code lives in
`components/`, `lib/`, `stores/` and `utils/`.

| Path | Contents |
|---|---|
| `features/trip-planner/` | Form (react-hook-form + zod), place autocomplete, route cards, the plan request |
| `features/route-map/` | Route and checkpoint layers, popups, fit-to-bounds |
| `features/weather-heatmap/` | Corridor request, heatmap layer, timeline, playback, truck marker |
| `components/map/` | The shared MapLibre map and its layer slots |
| `lib/` | Typed API client (openapi-fetch); every failure becomes one `ApiError` |
| `stores/` | Route selection and hover, shared by the cards and the map |
| `types/api.gen.ts` | Generated from `backend/openapi.yaml`; never edited by hand |

**State:**
- Server data lives in TanStack Query; UI state lives in small zustand stores.
- The map, heatmap and truck subscribe to the stores directly. Dragging the timeline or playing
  it doesn't re-render the React tree, only the small timeline panel.

**Map layering:** invisible "slot" layers sit under the basemap labels. Weather goes below the
routes, and routes go below the labels, without any feature needing another's layer ids.

**Heatmap:** a MapLibre canvas source with one pixel per grid cell. The GPU smooths it into a
continuous field. Colours come from per-metric lookup tables, so a frame is drawn without
allocating.

## Deployment

| | Where | How |
|---|---|---|
| API | Render (Docker) | `render.yaml`. Multi-stage image running as non-root, gunicorn with one 8-thread worker so every request shares the in-memory cache, WhiteNoise for static files. `HealthCheckMiddleware` answers `/api/v1/health/` before host checks, because the platform probes the container's internal address. |
| Web | Vercel | Root `frontend/`, `frontend/vercel.json`. Hashed assets are cached for a year, and security headers are set. |
| CI | GitHub Actions | Lint, types and tests for both apps. Checks the API types haven't drifted. Builds the image, runs `check --deploy` and waits for a healthy container. |

Production settings refuse to start without a secret key or allowed hosts. Deploy checks warn
when CORS origins are missing or not HTTPS.
