import pytest

from apps.risk.levels import RiskLevel
from apps.trips.domain.scoring import score_route
from tests.unit.trips.builders import ROUTE, checkpoint

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = RiskLevel


def test_totals_miles_per_level() -> None:
    result = score_route(
        ROUTE,
        [checkpoint(LOW, miles=10), checkpoint(SEVERE, miles=5), checkpoint(LOW, miles=2.5)],
    )

    assert result.miles_at(LOW) == 12.5
    assert result.miles_at(SEVERE) == 5
    assert result.miles_at(HIGH) == 0
    assert result.worst_level is SEVERE


def test_average_risk_is_weighted_by_miles() -> None:
    result = score_route(ROUTE, [checkpoint(LOW, miles=30), checkpoint(SEVERE, miles=10)])

    assert result.average_risk == pytest.approx((0 * 30 + 3 * 10) / 40)


def test_checkpoints_without_weather_are_unrated() -> None:
    result = score_route(ROUTE, [checkpoint(HIGH, miles=10), checkpoint(None, miles=20)])

    assert result.unrated_miles == 20
    assert result.average_risk == 2.0
    assert result.worst_level is HIGH


def test_route_without_any_weather() -> None:
    result = score_route(ROUTE, [checkpoint(None)])

    assert result.average_risk == 0.0
    assert result.worst_level is None


def test_carries_route_distance_and_duration() -> None:
    result = score_route(ROUTE, [])

    assert result.distance_miles == ROUTE.distance_miles
    assert result.duration_seconds == ROUTE.duration_seconds
