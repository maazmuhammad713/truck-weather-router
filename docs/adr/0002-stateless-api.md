# 0002 — A stateless API with no database

**Status:** accepted

## Context

A trip plan depends on the routes and on the forecast at the moment it is asked for. Forecasts
change hourly, so a stored plan goes stale almost at once. There are no users, accounts or saved
trips to keep.

## Decision

- **No database.** The API has no models and doesn't persist plans. Each request computes its
  answer from the providers.
- **Caching instead.** Repeat work is avoided by caching provider responses, each for as long
  as it stays meaningful:

  | What | How long |
  |---|---|
  | Routes | 6 h |
  | Place search | 24 h |
  | Weather, per point and hour | 30 min |
  | NWS grid lookups | 7 days |

- **The cache is in process by default.** A shared Redis cache can be switched on with
  `CACHE_URL`.
- **SQLite remains only for Django's own internals.**

## Consequences

- Scaling out is just adding instances; there are no migrations and no data to back up.
- On a free instance that sleeps, the in-process cache is lost, so the first requests after
  waking are slower. A shared Redis fixes that without code changes.
- Saved or shared plans would need storage, and so a new decision.
