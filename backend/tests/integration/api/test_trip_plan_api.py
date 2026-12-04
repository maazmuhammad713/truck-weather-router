from datetime import timedelta
from typing import Any

import pytest
from django.test import Client

from tests.fakes import NOW, FakeRoutingProvider, FakeWeatherProvider

URL = "/api/v1/trips/plan/"


def payload(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "origin": {"lat": 39.0, "lng": -105.0},
        "destination": {"lat": 41.0, "lng": -105.0},
        "departure_at": (NOW + timedelta(hours=1)).isoformat(),
        "load_lbs": 45_000,
        "checkpoint_interval_miles": 25,
    }
    body.update(changes)
    return body


def post(client: Client, body: dict[str, Any]) -> Any:
    return client.post(URL, data=body, content_type="application/json")


def test_returns_ranked_routes_with_checkpoints(client: Client) -> None:
    response = post(client, payload())

    assert response.status_code == 200
    plan = response.json()
    assert plan["checkpoint_interval_miles"] == 25
    assert plan["recommendation"]["route_id"] == plan["routes"][0]["id"]
    assert "Severe" in plan["recommendation"]["reason"]

    route = plan["routes"][0]
    assert route["geometry"][0] == [-105.0, 39.0]
    assert set(route["summary"]["miles_by_level"]) == {
        "low",
        "moderate",
        "high",
        "severe",
        "no_travel",
    }
    start = route["checkpoints"][0]
    assert start["location"] == {"lat": 39.0, "lng": -105.0}
    assert start["mile"] == 0.0
    assert start["eta"] == payload()["departure_at"].replace("+00:00", "Z")

    checkpoint = next(c for c in route["checkpoints"] if c["weather"]["wind_mph"] == 5.0)
    assert checkpoint["risk"] == {
        "level": "low",
        "score": 0,
        "drivers": [],
        "hazards": [
            {"hazard": "wind", "value": 5.0, "level": "low", "raised_by_load": False},
            {"hazard": "rain", "value": 0.0, "level": "low", "raised_by_load": False},
            {"hazard": "snow", "value": 0.0, "level": "low", "raised_by_load": False},
        ],
    }


def test_explains_load_raised_wind_risk(client: Client) -> None:
    plan = post(client, payload()).json()

    risky = next(
        checkpoint
        for route in plan["routes"]
        for checkpoint in route["checkpoints"]
        if checkpoint["risk"]["level"] == "severe"
    )
    (driver,) = risky["risk"]["drivers"]
    assert driver == {"hazard": "wind", "value": 40.0, "level": "severe", "raised_by_load": True}


def test_defaults_checkpoint_interval(client: Client) -> None:
    body = payload()
    del body["checkpoint_interval_miles"]

    assert post(client, body).json()["checkpoint_interval_miles"] == 25


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"origin": None}, "origin"),
        ({"destination": {"lat": 95, "lng": 0}}, "destination"),
        ({"load_lbs": 0}, "load_lbs"),
        ({"load_lbs": 90_000}, "load_lbs"),
        ({"checkpoint_interval_miles": 15}, "checkpoint_interval_miles"),
        ({"departure_at": "tomorrow"}, "departure_at"),
        ({"departure_at": "2026-12-04T06:00:00"}, "departure_at"),
    ],
    ids=["origin", "destination", "load-0", "load-90000", "interval", "not-a-time", "no-offset"],
)
def test_rejects_malformed_requests(client: Client, changes: dict[str, Any], field: str) -> None:
    response = post(client, payload(**changes))

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "invalid_request"
    assert field in error["details"]


def test_rejects_departure_in_the_past(client: Client) -> None:
    response = post(client, payload(departure_at=(NOW - timedelta(days=1)).isoformat()))

    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "invalid_input",
        "message": "Departure time is in the past.",
        "details": {"field": "departure_at"},
    }


def test_reports_missing_weather_instead_of_a_recommendation(
    client: Client, weather_provider: FakeWeatherProvider
) -> None:
    weather_provider._available = False

    response = post(client, payload())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "weather_unavailable"


def test_reports_unroutable_trips(client: Client, routing_provider: FakeRoutingProvider) -> None:
    routing_provider._routes = []

    response = post(client, payload())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "route_not_found"
