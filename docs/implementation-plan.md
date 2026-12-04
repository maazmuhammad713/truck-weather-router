# Implementation plan

> The plan this project was built from. Sections 1–3 are the design as written before any code;
> each phase in section 4 ends with a **Result** note recording what was actually built, and where
> and why it departed from the plan. For the current design, see [architecture.md](architecture.md).

---

## 0. Toolchain

| Area | Choice |
|---|---|
| Backend | Python 3.14, Django 6, Django REST Framework, drf-spectacular, httpx, pydantic |
| Backend tooling | `venv` + `pyproject.toml` + pinned `requirements/*.txt`; ruff, mypy (strict), pytest, respx |
| Frontend | Node 22, pnpm, Vite, React, TypeScript (strict), Vitest |
| Infrastructure | Docker for the production image; Redis optional (in-memory cache by default) |

**Compatibility check in Phase 0:** confirm the chosen Django/DRF versions officially support Python 3.14
(Django 6.0 does), falling back to 3.13 if any dependency lags. Production pins the same minor version in the Dockerfile.

**External services (all free):**
- OpenRouteService API key — routing (`driving-hgv`) and geocoding.
- Open-Meteo — weather, no key.
- Map tiles — OpenFreeMap basemap styles, no key.

---

## 1. Architecture

### 1.1 Principles

- **Layers, one job each.** HTTP (views, serializers) → application services (use cases) → domain (pure logic) → integrations (external APIs).
  Views stay thin; business rules never live in serializers or views.
  This follows the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide/blob/master/README.md): services hold the logic, one API per operation, separate input and output serializers.
- **Pure domain core.** Risk classification, checkpoint sampling, scoring and ranking are plain Python
  (dataclasses, enums), with no Django or HTTP. That makes them fast to unit-test and easy to explain.
- **Ports and adapters for providers.** Each external service sits behind a `Protocol`
  (`RoutingProvider`, `GeocodingProvider`, `WeatherProvider`). Concrete adapters (OpenRouteService, Open-Meteo)
  are wired in one place, so swapping a provider touches one file.
- **Reusable core.** Shared base pieces (HTTP client, error types, cache helper, geo math, error handler)
  live in `core/`, and every feature builds on them.
- **Rules are data.** Thresholds and load rules are declared as tables, not `if` chains, so the code matches the rule table one-to-one.
- **Typed contract end to end.** drf-spectacular generates OpenAPI, and `openapi-typescript` generates the frontend types from it, so the backend and frontend cannot drift apart.
- **Comments explain *why*, never *what*.** No filler docstrings. Public functions get type hints and short docstrings where they help.

### 1.2 Request flow

```
POST /api/v1/trips/plan
  └─ TripPlanView (thin)
       ├─ TripPlanInputSerializer        → shape/type validation
       ├─ validate_trip_request()        → domain rules (window, load range, origin != dest)
       └─ TripPlannerService.plan()
            ├─ GeocodingProvider.resolve()          (if text given)
            ├─ RouteAlternativesService.get(3)      → RoutingProvider + via-point fallback
            ├─ CheckpointSampler.sample(route, interval_mi)   (pure)
            ├─ EtaEstimator.assign(checkpoints, departure)     (pure)
            ├─ WeatherService.at(points, times)    → WeatherProvider (batched, cached, concurrent)
            ├─ RiskClassifier.classify(sample, load)           (pure)
            ├─ RouteScorer.score(route)                         (pure)
            └─ RouteRanker.rank(scores)  → recommendation + reason   (pure)
       └─ TripPlanOutputSerializer
```

### 1.3 Backend layout

```
truck-weather-router/
└─ backend/
   ├─ pyproject.toml              # ruff, mypy, pytest, coverage config
   ├─ requirements/
   │  ├─ base.txt  dev.txt  prod.txt
   ├─ manage.py
   ├─ config/
   │  ├─ settings/ base.py  local.py  production.py  test.py
   │  ├─ urls.py   wsgi.py   asgi.py
   ├─ apps/
   │  ├─ core/                       # reusable base; no feature knowledge
   │  │  ├─ exceptions.py            # ApplicationError → ValidationError, ProviderError, NotFoundError …
   │  │  ├─ api/
   │  │  │  ├─ exception_handler.py  # one error envelope: {error:{code,message,details}}
   │  │  │  └─ views.py              # HealthView
   │  │  ├─ http/
   │  │  │  └─ client.py             # BaseHttpClient: httpx, timeouts, retry+backoff, structured logging
   │  │  ├─ cache.py                 # cache_key(), get_or_set typed helper
   │  │  ├─ concurrency.py           # bounded thread-pool fan-out helper
   │  │  ├─ geo.py                   # Coordinate, haversine, interpolate, bbox, polyline decode
   │  │  └─ units.py                 # METERS_PER_MILE, conversions
   │  ├─ integrations/
   │  │  ├─ geocoding/  base.py (Protocol + DTOs)  openrouteservice.py
   │  │  ├─ routing/    base.py                    openrouteservice.py
   │  │  └─ weather/    base.py                    open_meteo.py
   │  ├─ risk/                       # pure domain
   │  │  ├─ levels.py                # RiskLevel(IntEnum): LOW…NO_TRAVEL
   │  │  ├─ thresholds.py            # declarative bands per hazard (half-open intervals)
   │  │  ├─ load_rules.py            # wind × load escalation rules
   │  │  └─ classifier.py            # classify(conditions, load_lbs) -> RiskAssessment(level, drivers)
   │  └─ trips/
   │     ├─ api/
   │     │  ├─ urls.py
   │     │  ├─ views.py              # TripPlanView, GeocodeSearchView, CorridorForecastView
   │     │  └─ serializers.py        # *InputSerializer / *OutputSerializer per endpoint
   │     ├─ validators.py            # domain-level request validation
   │     ├─ domain/
   │     │  ├─ models.py             # Route, Checkpoint, RouteScore, TripPlan (frozen dataclasses)
   │     │  ├─ sampling.py           # checkpoint placement along polyline
   │     │  ├─ eta.py                # cumulative duration → arrival time
   │     │  ├─ scoring.py            # miles per level, distance-weighted avg risk
   │     │  └─ ranking.py            # lexicographic recommendation + reason
   │     ├─ services/
   │     │  ├─ route_alternatives.py # guarantee 3 distinct routes (via-point fallback, dedupe)
   │     │  ├─ weather_sampling.py   # batch points → provider, pick hour per ETA
   │     │  ├─ corridor_forecast.py  # heatmap grid + 0–48 h frames
   │     │  └─ trip_planner.py       # orchestrates the use case
   │     └─ providers.py             # composition root: builds adapters from settings
   └─ tests/
      ├─ conftest.py  factories.py
      ├─ fixtures/                   # recorded provider JSON responses
      ├─ unit/        risk/ trips/ core/
      └─ integration/ api/  integrations/   # respx-mocked httpx, DRF APIClient
```

No database models: there is nothing to persist. SQLite stays only for Django's own internals.
A separate ADR records that choice.

### 1.4 Frontend layout ([bulletproof-react](https://github.com/alan2207/bulletproof-react) feature-based structure)

```
frontend/
├─ src/
│  ├─ app/            App.tsx  providers.tsx (QueryClient, ErrorBoundary)
│  ├─ config/         env.ts (zod-validated import.meta.env)
│  ├─ lib/            api-client.ts (fetch wrapper, error normalisation)  query-client.ts
│  ├─ types/          api.gen.ts (generated from OpenAPI — do not edit)
│  ├─ components/
│  │  ├─ ui/          Button  Card  Badge  Slider  Spinner  Toggle  (small, unstyled-logic primitives)
│  │  └─ layout/      AppShell  Sidebar
│  ├─ features/
│  │  ├─ trip-planner/
│  │  │  ├─ api/          plan-trip.ts (request fn + useTripPlan)  search-places.ts
│  │  │  ├─ components/   TripForm  PlaceAutocomplete  RouteList  RouteCard  RecommendationSummary
│  │  │  └─ schemas/      trip-form.schema.ts (zod + react-hook-form)
│  │  ├─ route-map/
│  │  │  ├─ components/   RouteMap  RoutesLayer  CheckpointsLayer  CheckpointPopup  RiskLegend  TruckMarker
│  │  │  └─ hooks/        useFitToRoutes
│  │  └─ weather-heatmap/
│  │     ├─ api/          get-corridor-forecast.ts
│  │     ├─ components/   HeatmapLayer  ForecastTimeline  PlaybackControls  MetricToggle
│  │     └─ hooks/        useForecastPlayback (rAF-driven)
│  ├─ stores/         map-ui.store.ts (zustand: selectedRouteId, forecastHour, metric)
│  └─ utils/          format.ts (mi, h:mm, dates)  risk-palette.ts
├─ eslint.config.js  prettier  tsconfig (strict)  vitest.config.ts
```

Rules: features don't import from each other (shared code goes to `components/`, `lib/` or `utils/`).
Server state lives in TanStack Query and UI state in zustand; nothing is duplicated between them.

### 1.5 Tooling and quality gates

| Area | Backend | Frontend |
|---|---|---|
| Format / lint | ruff (format + lint, isort rules) | oxlint (Vite's current default; react-hooks, import cycles, no `any`) + prettier |
| Types | mypy `--strict` on `risk/`, `trips/domain`, `core/`; django-stubs | `tsc --noEmit`, `strict: true` |
| Tests | pytest, pytest-django, respx, coverage ≥ 90 % on domain | vitest + Testing Library on key logic and components |
| Hooks | pre-commit (ruff, mypy, end-of-file, trailing whitespace) | lint-staged via pre-commit |
| CI | GitHub Actions: lint → type-check → test, both apps, on PR and push |
| Commits | Conventional Commits, small and focused, one concern each |

---

## 2. Domain decisions (go into `docs/risk-model.md`)

1. **Bands are half-open** `[lower, upper)`: wind 25–34 means `25 ≤ w < 35`.
   For rain and snow, where the table's ranges share edges, a shared edge belongs to the higher band (0.25 in/hr → High).
   "No Travel" for rain and snow is strictly `> 1.00` / `> 3.0`, exactly as the table states. That makes Severe `[0.50, 1.00]` closed on top.
2. **Checkpoint level** = worst of wind, rain and snow, after wind is escalated by the load rules:
   - ≥ 55 mph → No Travel (any load)
   - 45–54 mph and > 30,000 lb → No Travel
   - 35–44 mph and > 40,000 lb → Severe
   - The result stores **which hazard drove the level**, for the UI.
3. **Units:** Open-Meteo is called with `wind_speed_unit=mph` and `precipitation_unit=inch`.
   Rain uses `rain` and snow uses `snowfall` (hourly totals = in/hr). Wind uses sustained `wind_speed_10m`; gusts are shown but not scored.
4. **Checkpoints:** every N miles (10, 25 or 50, chosen by the user) along the geometry, plus origin and destination.
   Each checkpoint covers half the gap to each neighbour, so the miles per level add up to the route length.
5. **ETA:** the route's per-step durations are spread over its coordinates in proportion to distance, then summed to each checkpoint and added to the departure time.
   The forecast hour is the one nearest the ETA.
6. **Ranking** sorts by `(no_travel_miles, severe_miles, high_miles, avg_risk, duration)`.
   No Travel counts as worse than Severe. Average risk is distance-weighted on a 0–4 scale.
   The reason text states the deciding criterion ("12 fewer Severe miles than Route B; 18 min longer").
7. **Departure window:** not in the past, and the whole trip must fit inside the forecast horizon (16 days).
   Load is 1–80,000 lb.
8. **Heatmap timeline:** hour 0 is the departure time and the slider runs 0–48 h.
   A truck marker shows where the selected route's truck is at the chosen hour.

---

## 3. API contract (v1)

| Method | Path | Purpose |
|---|---|---|
| GET  | `/api/v1/health` | Liveness check |
| GET  | `/api/v1/places?q=` | Geocoding autocomplete (debounced on the client, cached on the server) |
| POST | `/api/v1/trips/plan` | Body: `{origin, destination, departure_at, load_lbs, checkpoint_interval_mi}` → three routes (geometry, summary, checkpoints, scores), `recommended_route_id`, `reason` |
| POST | `/api/v1/weather/corridor` | Body: `{bbox, route geometries (simplified), start_at, hours: 48, load_lbs}` → `{cells: [[lat,lng]], times: [], risk: int8[][], wind: [][], precip: [][]}` (compact, column-oriented) |
| GET  | `/api/schema/` + `/api/docs/` | OpenAPI and Swagger UI |

Errors always come back in one shape: `{"error": {"code": "provider_unavailable", "message": "...", "details": {...}}}`.

---

## 4. Phases

Each phase ends with green lint, type checks and tests, and one or more focused commits.
After Phase 4 the backend contract is fixed, so frontend Phases 5–7 can run alongside backend hardening.

### Phase 0 — Bootstrap ✅ (commit `b07ab8c`)
Result: Python 3.14 with Django 6.0.11 (the newest series every dependency declares support for), DRF 3.18 and drf-spectacular.
Frontend: React 19, TypeScript 7, Vite 8, Vitest 5.
Settings split and environment config were done here, ahead of Phase 1.

- `git init` the monorepo `truck-weather-router/` with `backend/`, `frontend/`, `docs/`, `.github/workflows/`.
- Backend: create the venv, check Python 3.14 compatibility, write `pyproject.toml` and `requirements/*.txt`, add `.env.example` and `.editorconfig`.
- Frontend: `pnpm create vite` (React + TS). Set up eslint, prettier, vitest, path aliases (`@/`).
- Set up pre-commit and a CI skeleton.
- **Done when:** `pytest` and `pnpm test` both run (empty) and CI passes.

### Phase 1 — Backend core ✅ (commit `4d11692`)
Result: 64 tests, 100% branch coverage, strict mypy clean, and the OpenAPI schema validates strictly.
Health check is at `/api/v1/health/`. Error HTTP statuses: 422 invalid input, 404, 502 provider error, 503 provider unavailable.

- Split settings and load env with django-environ; DRF config; CORS; logging config.
- `core/`: exception hierarchy and error handler, `BaseHttpClient` (timeouts, retries, logging), cache helper, `geo.py`, `units.py`, concurrency helper.
- Health endpoint, drf-spectacular setup.
- **Done when:** unit tests for geo math and the HTTP client's retry behaviour pass; `/api/docs/` renders.

### Phase 2 — Risk domain ✅ (commit `5db421b`)
Result: `apps/risk/` contains levels.py, scales.py, load_rules.py and model.py (`RiskModel.assess`). 121 tests, 100% coverage. Rules are written up in docs/risk-model.md.

- `levels.py`, `thresholds.py`, `load_rules.py`, `classifier.py`.
- Table-driven tests: every band edge (24.99 / 25 / 34.99 / 35 …), every load-rule combination, and a mix of hazards (the worst one wins).
- **Done when:** 100 % branch coverage on `risk/`.

### Phase 3 — Integrations ✅ (commit `463bc78`)
Result: `apps/integrations/` holds ports/ (interfaces and data types), openrouteservice/, open_meteo/ and factory.py. 173 tests, 100% coverage.
- Open-Meteo was checked against the live service.
- **OpenRouteService has not been checked live: no API key yet.** Its fixtures follow the documented layout; once a key is set, run one real request and save it as a fixture.
- The hosted ORS API only gives alternatives for routes up to 100 km, so long trips need the via-point fallback in Phase 4.

- Geocoding and routing adapters (ORS `driving-hgv` with `alternative_routes`, `weight` from the load), plus the weather adapter (Open-Meteo, batched multi-location requests).
- Map provider JSON into internal DTOs right at the boundary; nothing provider-specific leaks out.
- Tests with respx and recorded fixtures: success, timeout, 4xx/5xx, malformed payload.
- **Done when:** adapters return domain DTOs and every failure maps to a `ProviderError`.

### Phase 4 — Trip planning use case and API ✅ (commit `b40cf8f`)
Result: `apps/trips/` (domain: sampling, scoring, ranking, similarity; services: route_alternatives, trip_planner; validators), `apps/places/`, `apps/corridor/` (lattice grid plus hourly forecaster) and `integrations/caching.py`. 310 tests, 100% branch coverage, OpenAPI schema validates cleanly.
- ETA interpolation lives in sampling (no separate `eta.py`). Weather is cached per point in `CachedWeatherProvider` (no separate `weather_sampling` service).
- Live corridor check against Open-Meteo: Denver–Cheyenne, 90 cells at 0.2°, 49 hourly frames, 0.9 s cold.
- The trip plan endpoint still needs a live ORS check once a key is in `backend/.env`.

- Domain: `sampling.py`, `eta.py`, `scoring.py`, `ranking.py`.
- Services: `route_alternatives` (via-point fallback, de-duplicate routes that overlap more than about 85 %), `weather_sampling` (fetch concurrently, cache by `(lat, lng rounded, hour)`), `trip_planner`.
- API: views, input and output serializers, `validators.py`, URL versioning.
- `corridor_forecast` service and endpoint.
- Tests: domain units, an end-to-end API test on fixtures, and the ranking tie-break order.
- **Done when:** `POST /trips/plan` returns three ranked routes from fixtures in under ~2 s (warm cache).

### Phase 5 — Frontend foundation ✅ (commit `ce9e9d2`)
Result: 55 frontend tests. The app code is 7 KB gzipped, with vendor (99 KB gz) and MapLibre (296 KB gz) in separate cached chunks. Checked in the browser, in dev and in the production build.
- Styling: CSS Modules plus design tokens in `index.css`, no UI framework. The risk palette lives once in `utils/risk.ts` (hex and RGB, for CSS and deck.gl).
- The map is shared in `components/map/` (`MapView` + `useMap`), so route-map and heatmap features add layers without importing each other.
- API: openapi-fetch with `callApi()`, which turns every failure into one `ApiError`. `backend/openapi.yaml` is committed; a pytest test and a CI step catch drift.
- `gen:api` runs openapi-typescript through `npx`, pinned to TypeScript 5. TypeScript 7 no longer ships the compiler JS API, and pnpm resolves the peer dependency to the root TypeScript 7.
- MapLibre 6 needs `setWorkerUrl()` with a `?url` import, or its worker fails to load under Vite.

- Providers, env validation, `api-client`, query client, type generation script (`pnpm gen:api`).
- UI primitives, app shell layout, risk palette (colour-blind safe, defined once).
- MapLibre base map with a free style.

### Phase 6 — Planner UI and map ✅ (commit `5fca59a`)
Result: 99 frontend tests. Checked in the browser against the real backend: real Open-Meteo weather, real risk and ranking, with routing and geocoding stubbed (no ORS key yet).
- The plan is a `useMutation`, so each "Find routes" press fetches a fresh forecast; it retries transient failures like a query. `RouteMapLayers` is keyed by `submittedAt`, so each new plan refits the view and clears popups.
- Selection and hover live in a zustand store (`stores/route-selection.store.ts`), shared by the cards and the map without re-rendering the map tree.
- On the map, the selected route is drawn as risk-coloured stretches. Each checkpoint covers half the gap to each neighbour, as in the backend's scoring, scaled from provider miles to geometry miles. Route lines go under the basemap labels; checkpoints go on top.
- `MapView` destroys the map one microtask after unmount, so children can remove their layers first.
- Removed the TanStack Query devtools: its button covered the route cards.
- Live run: the US-287 Laramie detour was rejected by the alternatives filter (too slow), so 2 routes were returned. The recommendation came down to average risk (0.00 vs 0.26).

- Trip form: react-hook-form + zod, place autocomplete, departure date/time, load, interval toggle.
- Route list and cards: duration, miles, miles per risk level (stacked bar), average risk, Recommended badge, reason.
- Map layers: three routes (the recommended one emphasised; hover or select is synced with the cards), checkpoint markers coloured by risk, popup with ETA, values, level and driver, fit-to-bounds.
- Loading, empty and error states.

### Phase 7 — Heatmap and timeline ✅ (commit `2f8e675`)
Result: 130 frontend tests. Checked in the browser against a local backend (live Open-Meteo): the heatmap draws under the routes, the Risk/Wind/Rain/Snow switch works, playback runs smoothly to +48 h and the truck arrives at Cheyenne. Console clean.
- **Deviation:** a MapLibre canvas source plus a raster layer instead of deck.gl. One texel per grid cell, painted with `putImageData`, then smoothed by the GPU's linear filtering. Hours blend continuously. This adds no bundle weight (deck.gl is about 400 kB) and works with the existing FakeMap tests.
- Grid model (`model/heatmap-grid.ts`): values are flattened into Float32Arrays once per forecast, and each metric has a 256-entry colour lookup table, so drawing a frame allocates nothing. Canvas rows are spaced in Mercator so the image lines up with the map. Transparent cells take a neighbour's colour at zero alpha, so edges fade out instead of going dark.
- Timeline store (`features/weather-heatmap/stores`): the heatmap and truck subscribe directly, so only the small panel re-renders. The canvas source plays for 250 ms after each draw, then pauses to stop texture uploads.
- Map layer slots (`components/map/map-slots.ts`): invisible anchors under the labels. Weather sits below the routes, which sit below the labels, and no feature needs another's layer ids.
- If the forecast overlay fails, the timeline still plays the truck. The panel shows "unavailable" with a Retry button.
- The map fit now pads the bottom so the panel doesn't hide the route.
- Not done: no Chrome Performance panel profile. The browser pane only runs animation frames while visible; it measured 31 rAF/s with no dropped playback.

- Fetch all 49 frames once. The slider and Play only change `forecastHour`; no refetch.
- deck.gl layer through `MapboxOverlay` (interleaved): `GridCellLayer` / `ColumnLayer` coloured by risk, or by raw wind or precipitation through the metric toggle.
  Use `updateTriggers` with only the hour index, plus a short colour transition.
- Precompute colours per frame once (typed arrays) so dragging allocates nothing.
- Truck marker on the selected route at the current hour.
- **Done when:** dragging the slider holds about 60 fps in the Chrome Performance panel, with no React re-render of the map tree.

### Phase 8 — Hardening and polish ✅ (commits `9cbeea8`, `5a33e0f`)
Result: 322 backend tests (`apps/` still 100% branch coverage) and 131 frontend tests.
- Edge cases audit:
  - These were already handled in earlier phases: address not found (autocomplete "No matching places"), unroutable pair (ORS 2009/2010 → `route_not_found`), too long for ORS (2004 → `trip_too_long`), origin equals destination (client refine plus server rule).
  - Very long routes: `PlanningPolicy.max_checkpoints_per_route = 100`. The spacing widens to the next standard interval (10 → 25 → 50 mi), or beyond 50 mi if needed. The plan returns the spacing it actually used and adds an advisory.
  - Provider partly down: failed Open-Meteo batches leave their points unrated, and the existing advisory ("Weather data was unavailable for N mi") reports them. The request fails only if every batch fails. Empty forecasts are never cached.
- Errors in the UI: "Try again" is hidden for 4xx errors other than 429, since repeating the request can't help. `route_not_found` and `trip_too_long` come with a suggested next step.
- Accessibility: the timeline's live region announces overlay state only. The truck position updates every frame and stays out of it. The slider is a native range input with `aria-valuetext`.
- Tablet (768–1023 px): the sidebar narrows to 320 px and departure/load stack. Phones already stacked the map above the sidebar.
- Profiling (demo backend, live Open-Meteo, Denver–Cheyenne): GZipMiddleware shrinks the corridor from 71 KB to 9.2 KB and the plan from 11.3 KB to 1.5 KB. Plan time is 0.4–0.9 s; corridor 0.7 s cold and 0.3 s cached. App JS is 15 KB gzipped (MapLibre in its own 301 KB chunk).
- Not covered: a long cross-country trip against real ORS (still no API key).

- Edge cases:
  - Address not found
  - Unroutable pair (e.g. across an ocean)
  - Very long route (cap the number of checkpoints)
  - Provider down (partial failure message)
  - Origin equals destination
- Accessibility: keyboard slider, aria labels, contrast. Responsive down to tablet.
- Profiling: response time, payload size (gzip), memoised map layers.

### Phase 9 — Deployment ✅ (commits `18866d7`, `299159f`, `a63f061`, `8d5ce18`, `3a672ad`)
**Live:**
- Frontend: https://haul-weather-router.vercel.app (Vercel, root directory `frontend`)
- API: https://truck-weather-router-api.onrender.com (Render free; it sleeps after 15 minutes, so the first request takes about 30–50 s)
- Repo: https://github.com/maazmuhammad713/truck-weather-router
- On Render, `CORS_ALLOWED_ORIGINS` is `https://haul-weather-router.vercel.app`.
- End-to-end check passed on 2026-12-03: place search, Denver→Cheyenne plan (2 routes), weather overlay, playback, and no console errors.

**Found during the deploy:**
- **heigit gateway Accept header:** directions return 406 unless `Accept` includes `application/geo+json` (fixed in `a63f061`).
- **Open-Meteo on Render:** the free tier answers 429 to Render's shared outgoing IPs, while the same request from a local machine works. Added `FallbackWeatherProvider`, which uses Open-Meteo first and api.weather.gov (NWS) second (`8d5ce18`):
  - NWS is free, needs no key and covers the US only.
  - If Open-Meteo is unavailable, the provider skips it for 5 minutes.
  - Grid-cell lookups are cached for 7 days. The first corridor call takes about 17 s and later calls about 0.7 s. The cache is in memory, so it is lost whenever the free instance sleeps.
  - While Open-Meteo is down, points outside the US get no rating.
- Pinned `engines.node` to `22.x` (`3a672ad`).

**Before the deploy:**
Result: 329 backend tests (100% branch coverage). The image builds (316 MB) and becomes healthy in about 4 s. `check --deploy` is clean, with 2 checks silenced on purpose.
- **Found and fixed:** api.openrouteservice.org was shut down on 2026-11-24 and answers 410. Directions moved to `api.heigit.org/openrouteservice` and geocoding to `api.heigit.org/pelias/v1`, so each now has its own base URL setting. The same API key works.
- **Health check:** `HealthCheckMiddleware` answers `/api/v1/health/` before host validation and the HTTPS redirect, because platform probes use the container's internal address.
- **Deploy checks:** `core.W001`/`W002` warn when CORS origins are empty or not HTTPS. Silenced: `security.W003`, since there is no CSRF surface (no cookies), and `security.W021` (HSTS preload).
- **Image:** multi-stage, non-root, statics collected at build. Gunicorn uses gthread with a 90 s timeout; one worker × 8 threads, so requests share the in-memory cache (two workers each warmed their own, making the same request 5 s or 23 s depending on which one answered).
- **Container smoke test (local):**
  - The IP probe returns 200.
  - Plain HTTP gets a 301 to HTTPS.
  - Unknown hosts get 400.
  - CORS allows only the app's origin.
  - HSTS is set and the docs are served.
- **CI:** an `image` job builds the image, runs `check --deploy` and waits for the container to be healthy.

- Backend: multi-stage Dockerfile, gunicorn, WhiteNoise, `production.py`, health check, deployed to Render (a `render.yaml` blueprint).
  Redis cache is optional through `REDIS_URL`.
- Frontend: Vercel with `VITE_API_BASE_URL`. Exact-origin CORS.
- Smoke test against the deployed URLs.

### Phase 10 — Documentation and walkthrough ✅
Result: README rewritten (what it does, Mermaid architecture, local and Docker quick start, configuration, quality checks, deployment, data sources). Added `docs/architecture.md`, extended `docs/risk-model.md` with sampling, scoring, ranking and advisories, and wrote ADRs 0001–0003. The README links the live app rather than embedding a screenshot.

- `README.md`:
  - What it does, screenshot or GIF, quick start (local and Docker), environment variables, scripts
  - An architecture diagram (Mermaid)
  - Testing and deployment
- `docs/architecture.md` (layers, request flow, provider abstraction).
- `docs/risk-model.md` (rules, boundaries, ranking, assumptions).
- `docs/adr/`: 0001 provider choice, 0002 stateless (no database), 0003 heatmap frame strategy.
- Walkthrough: demo → load change flips the recommendation → timeline → code tour of risk, ranking and tests → trade-offs.

### Review fixes ✅
An independent review and test pass against the live deployment found:
- **No weather, but a recommendation anyway.** Ten days out, only NWS (7-day range) was answering, so every checkpoint was unrated and the plan still said "Equal weather risk". The planner now refuses with `weather_unavailable` (503) when no checkpoint has a forecast.
- **Times without an offset were read as UTC.** `AwareDateTimeField` rejects them (400) on the trip and corridor endpoints.
- **Inconsistent speed.** Two workers each warmed their own in-memory cache, so a repeat request took 5 s or 23 s depending on which one answered. The image now runs one worker with 8 threads by default.
- **Fewer than three routes on short trips.** When the strict filters leave fewer than three, the most distinct rejected candidates fill in under looser limits (95% overlap, 2× time).
- **Docs:** `architecture.md` listed invalid fields as 422; they are 400 (`invalid_request`), and only rule violations are 422.
- **Checked and correct:** load and interval range checks, past departure, same origin and destination, a point in the ocean, and New York → Los Angeles (3 routes; 10 mi widened to 50 mi with an advisory shown in the app).

---

## 5. Risks and mitigations

| Risk | Mitigation |
|---|---|
| ORS returns fewer than 3 alternatives (its alternatives feature is limited on long routes) | Via-point fallback in `route_alternatives`, built and tested in Phase 4 |
| Open-Meteo rate limits | Batched multi-location calls, cache rounded to 0.1° per hour, bounded concurrency |
| A Python 3.14 package gap | Checked in Phase 0; fall back to 3.13 |
| Heatmap payload size | Column-oriented int8/float32 arrays, corridor-only cells, gzip |
| Free hosting cold starts | Health ping before the demo; documented in the README |
