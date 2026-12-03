# 0001 — Routing, geocoding and weather providers

**Status:** accepted · revised after deployment (weather fallback)

## Context

The app needs:
- truck-aware routes with alternatives;
- place search;
- hourly forecasts of wind, rain and snow at arbitrary points, about two days ahead.

Everything has to run on free tiers, with no billing set up.

## Decision

- **Routing and geocoding: openrouteservice.**
  - Its `driving-hgv` profile takes vehicle weight, so routes avoid weight-restricted roads.
  - It returns alternative routes.
  - The same free key covers Pelias place search.
  - Calls go through the `api.heigit.org` gateway, which replaced `api.openrouteservice.org`.
- **Weather: Open-Meteo first, the US National Weather Service as fallback.**
  - Open-Meteo needs no key, forecasts worldwide, returns many locations per request and
    reports in mph and inches directly.
  - Its free tier is rate-limited per IP address, though, and on shared hosting the shared
    outgoing address hits that limit regardless of this app's own traffic.
  - The NWS API (`api.weather.gov`) is free, needs no key and isn't limited that way. It
    covers only the US, and it forecasts on a 2.5 km grid in irregular time intervals.
- **Fallback behaviour** (`FallbackWeatherProvider`):
  - Open-Meteo answers first.
  - Points it couldn't answer go to NWS.
  - If Open-Meteo reports itself unavailable, it is skipped for five minutes so requests
    don't wait on retries.
- Every provider sits behind a port (`RoutingProvider`, `GeocodingProvider`,
  `WeatherProvider`) and is mapped to domain types at the boundary. Swapping one changes an
  adapter and `integrations/factory.py`, nothing else.

## Consequences

- **Unrated points:** outside the US, when Open-Meteo is down there is no fallback and the points
  stay unrated. The plan reports them ("weather unavailable for N mi") instead of failing or
  treating them as calm.
- **NWS conversions:** the NWS data needs more conversion:
  - ISO-8601 intervals become hourly values;
  - km/h and mm become mph and inches;
  - multi-hour totals are spread across their hours;
  - snow's water content is taken out of the precipitation total so it isn't counted twice as
    rain.
- **NWS speed:** the first NWS request for an area looks up its grid cells (cached for a week),
  so a cold corridor forecast takes several seconds longer.
- **Alternatives on long trips:** openrouteservice only returns alternatives for shorter trips.
  For long ones, the app builds its own by routing through detour points
  (`RouteAlternativesFinder`).
