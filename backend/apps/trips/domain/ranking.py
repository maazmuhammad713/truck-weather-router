"""Route ranking.

Routes are compared on, in order:

1. miles in No Travel conditions,
2. miles in Severe conditions,
3. miles in High conditions,
4. mileage-weighted average risk,
5. travel time.

Each criterion only matters when every earlier one ties. Miles and risk are rounded before
comparing so that noise (a few hundred metres, a hundredth of a risk point) does not override
a later, more meaningful criterion such as a much shorter travel time.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from apps.risk.levels import RiskLevel
from apps.trips.domain.models import Recommendation, RouteOption, RouteScore

MILES_PRECISION = 1
RISK_PRECISION = 2


@dataclass(frozen=True, slots=True)
class Criterion:
    key: Callable[[RouteScore], float]
    explain: Callable[[RouteOption, RouteOption], str]


def _miles(level: RiskLevel) -> Callable[[RouteScore], float]:
    return lambda score: round(score.miles_at(level), MILES_PRECISION)


def _explain_miles(level: RiskLevel) -> Callable[[RouteOption, RouteOption], str]:
    def explain(best: RouteOption, other: RouteOption) -> str:
        return (
            f"Fewest miles in {level.label} conditions: "
            f"{format_miles(best.score.miles_at(level))} vs "
            f"{format_miles(other.score.miles_at(level))} on route {other.id}."
        )

    return explain


def _explain_average(best: RouteOption, other: RouteOption) -> str:
    return (
        f"Same exposure to High and worse conditions, with a lower average risk: "
        f"{best.score.average_risk:.2f} vs {other.score.average_risk:.2f} on route {other.id}."
    )


def _explain_duration(best: RouteOption, other: RouteOption) -> str:
    saved = other.score.duration_seconds - best.score.duration_seconds
    return (
        f"Equal weather risk and the fastest option, {format_duration(saved)} quicker "
        f"than route {other.id}."
    )


CRITERIA: tuple[Criterion, ...] = (
    Criterion(_miles(RiskLevel.NO_TRAVEL), _explain_miles(RiskLevel.NO_TRAVEL)),
    Criterion(_miles(RiskLevel.SEVERE), _explain_miles(RiskLevel.SEVERE)),
    Criterion(_miles(RiskLevel.HIGH), _explain_miles(RiskLevel.HIGH)),
    Criterion(lambda score: round(score.average_risk, RISK_PRECISION), _explain_average),
    Criterion(lambda score: score.duration_seconds, _explain_duration),
)


def ranking_key(score: RouteScore) -> tuple[float, ...]:
    return tuple(criterion.key(score) for criterion in CRITERIA)


def rank_routes(options: Sequence[RouteOption]) -> list[RouteOption]:
    """Best route first. Ties keep their original order (`sorted` is stable)."""
    return sorted(options, key=lambda option: ranking_key(option.score))


def recommend(ranked: Sequence[RouteOption]) -> Recommendation:
    if not ranked:
        raise ValueError("Cannot recommend from an empty list of routes.")
    best = ranked[0]
    return Recommendation(
        route_id=best.id,
        reason=_reason(best, ranked[1] if len(ranked) > 1 else None),
        advisories=_advisories(best),
    )


def _reason(best: RouteOption, runner_up: RouteOption | None) -> str:
    if runner_up is None:
        return "The only route available between these locations."
    for criterion in CRITERIA:
        if criterion.key(best.score) != criterion.key(runner_up.score):
            return criterion.explain(best, runner_up)
    return f"Equal to route {runner_up.id} on weather risk and travel time."


def _advisories(best: RouteOption) -> tuple[str, ...]:
    advisories = []
    if best.score.miles_at(RiskLevel.NO_TRAVEL) > 0:
        advisories.append("Every route crosses No Travel conditions. Consider delaying departure.")
    elif best.score.miles_at(RiskLevel.SEVERE) > 0:
        advisories.append("The recommended route still includes Severe conditions.")
    if best.score.unrated_miles > 0:
        advisories.append(
            f"Weather data was unavailable for {format_miles(best.score.unrated_miles)} "
            "of this route."
        )
    return tuple(advisories)


def format_miles(miles: float) -> str:
    return f"{miles:.1f} mi" if miles < 10 else f"{miles:.0f} mi"


def format_duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"
