# Risk model

How the weather at a single place and time is turned into a risk level for a truck.
Code: [`backend/apps/risk/`](../backend/apps/risk/).

## Levels

| Level | Score |
|---|---|
| Low | 0 |
| Moderate | 1 |
| High | 2 |
| Severe | 3 |
| No Travel | 4 |

The score is the enum value (`RiskLevel`), so levels compare and average naturally.

## Hazard bands

Each hazard is rated on its own scale. A band includes its lower bound and excludes its upper
bound: `[25, 35)` means 25 ≤ wind < 35.

| Hazard | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | < 25 | [25, 35) | [35, 45) | [45, 55) | ≥ 55 |
| Rain (in/hr) | < 0.10 | [0.10, 0.25) | [0.25, 0.50) | [0.50, 1.00] | > 1.00 |
| Snow (in/hr) | < 0.5 | [0.5, 1.0) | [1.0, 2.0) | [2.0, 3.0] | > 3.0 |

Boundary decisions:

- **Shared edges go up.** Where two bands meet at the same value (rain 0.25, snow 2.0), the value
  belongs to the more severe band.
- **No Travel for rain and snow is strictly greater than** 1.00 and 3.0 in/hr, so those exact
  values are still Severe.
- Fractional wind speeds are rated on the same half-open bands, so 34.9 mph is Moderate.

## Load-adjusted wind

A heavier trailer is more exposed to rollover and lane drift in crosswinds, so wind is re-rated
using the load:

| Wind | Load | Level |
|---|---|---|
| ≥ 55 mph | any | No Travel |
| [45, 55) mph | > 30,000 lb | No Travel |
| [35, 45) mph | > 40,000 lb | Severe |

Load thresholds are strict: exactly 30,000 lb at 50 mph stays Severe. Rules only ever raise a
level. When a rule raises wind, the assessment marks it (`raised_by_load`), so the UI can explain
why a moderate-looking wind is rated Severe.

## Combining hazards

1. Rate wind, rain and snow on their own scales.
2. Apply the load rules to wind.
3. The overall level is the worst of the three.
4. The hazards at that worst level are reported as its **drivers** (several when they tie, none
   when the level is Low).

## From checkpoints to a recommendation

Code: [`backend/apps/trips/domain/`](../backend/apps/trips/domain/).

**Checkpoints.**
- Checkpoints sit every 10, 25 or 50 miles along the route, plus the origin and destination.
  A last gap shorter than a quarter of the spacing is merged into the previous one, so the
  destination never gets a checkpoint a few hundred metres after the last one.
- Routes that would need more than 100 checkpoints are given the next wider spacing (or wider
  still), and the response says which spacing was used.

**Forecast hour.**
- A checkpoint's ETA is the departure time plus the route's own elapsed time at that point.
- Its weather comes from the forecast hour nearest that ETA, within 90 minutes. With no forecast
  that close, the checkpoint stays unrated.

**Miles per level.**
- Each checkpoint stands for the stretch of road halfway to each neighbour. Adding up those
  stretches by level gives the miles a route spends at each level, and the total equals the
  route's length.
- Unrated checkpoints count as *unrated miles*. They are left out of the average rather than
  treated as calm.

**Average risk.** The mileage-weighted mean of the level scores (0–4), over the rated miles only.

**Ranking.** Routes are compared on, in order:

1. miles in No Travel conditions
2. miles in Severe conditions
3. miles in High conditions
4. average risk
5. travel time

A criterion only matters when all earlier ones tie. Miles are compared to 0.1 mi and average
risk to 0.01, so trivial differences don't outweigh a real gain further down the list, such as a
much shorter drive. Routes that tie on everything keep the provider's order.

**Reason.** The recommendation names the first criterion where the winner beats the runner-up,
with both values, e.g. *"Fewest miles in Severe conditions: 12 mi vs 40 mi on route B."*

**Advisories.**

| Situation | Advisory |
|---|---|
| The best route still has No Travel miles | Every route is affected; suggest a later departure |
| The best route has Severe miles | Say so |
| Part of the route has no weather data | Report how many miles |
| The checkpoint spacing was widened | Say which spacing was used |

## Invalid input

Measurements and load must be finite and non-negative; anything else raises `ValueError`.
Data from providers is validated before it reaches the model.

## Changing the rules

Thresholds and load rules are data (`scales.py`, `load_rules.py`). A `HazardScale` refuses
thresholds that are out of order, and `RiskModel` accepts alternative scales or rules, so a
different policy can be plugged in and tested without touching the classification code.
