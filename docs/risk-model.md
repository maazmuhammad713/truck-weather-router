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

## Invalid input

Measurements and load must be finite and non-negative; anything else raises `ValueError`.
Data from providers is validated before it reaches the model.

## Changing the rules

Thresholds and load rules are data (`scales.py`, `load_rules.py`). A `HazardScale` refuses
thresholds that are out of order, and `RiskModel` accepts alternative scales or rules, so a
different policy can be plugged in and tested without touching the classification code.
