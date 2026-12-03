import copy
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
import respx
from django.core.cache.backends.locmem import LocMemCache

from apps.core.exceptions import ProviderError
from apps.core.geo import Coordinate
from apps.core.http.client import RetryPolicy
from apps.integrations.nws.client import NwsClient
from apps.integrations.nws.weather import NwsWeather
from tests.fixtures import load_json

BASE_URL = "https://nws.test"
POINTS = rf"{BASE_URL}/points/.*"
GRID_URL = f"{BASE_URL}/gridpoints/BOU/63,62"

DENVER = Coordinate(lat=39.7392, lng=-104.9903)
NEAR_DENVER = Coordinate(lat=39.7401, lng=-104.9911)
CALGARY = Coordinate(lat=51.05, lng=-114.07)
NOON = datetime(2026, 12, 3, 12, tzinfo=UTC)
TWO_PM = datetime(2026, 12, 3, 14, tzinfo=UTC)


@pytest.fixture
def client() -> Iterator[NwsClient]:
    with NwsClient(
        base_url=BASE_URL, user_agent="tests", retry_policy=RetryPolicy(max_attempts=1)
    ) as instance:
        yield instance


@pytest.fixture
def cache() -> LocMemCache:
    store = LocMemCache("nws-tests", {})
    store.clear()
    return store


@pytest.fixture
def weather(client: NwsClient, cache: LocMemCache) -> NwsWeather:
    return NwsWeather(client, cache=cache)


def grid(**layers: Any) -> dict[str, Any]:
    payload: dict[str, Any] = copy.deepcopy(load_json("nws/gridpoint_trimmed.json"))
    for name, layer in layers.items():
        if layer is None:
            del payload["properties"][name]
        else:
            payload["properties"][name] = layer
    return payload


def test_converts_grid_intervals_to_hourly_imperial_rates(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(url__regex=POINTS).respond(json=load_json("nws/point_denver.json"))
    respx_mock.get(GRID_URL).respond(json=grid())

    (forecast,) = weather.hourly_forecasts([DENVER], start=NOON, end=TWO_PM)

    rows = [
        (h.time.hour, h.wind_mph, h.gust_mph, h.rain_in_per_hr, h.snow_in_per_hr)
        for h in forecast.hours
    ]
    # 12:00-14:00: 5.08 mm of precipitation over two hours with 25.4 mm (1 in) of snow,
    # whose liquid share (a tenth) is taken out of the rain.
    expected: list[Any] = [
        (12, pytest.approx(10), pytest.approx(30), pytest.approx(0.05), pytest.approx(0.5)),
        (13, pytest.approx(20), pytest.approx(30), pytest.approx(0.05), pytest.approx(0.5)),
        # No gust forecast for this hour: the sustained wind stands in.
        (14, pytest.approx(20), pytest.approx(20), 0.0, 0.0),
    ]
    assert rows == expected


def test_identifies_itself_and_asks_for_geojson(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    points = respx_mock.get(url__regex=POINTS).respond(json=load_json("nws/point_denver.json"))
    respx_mock.get(GRID_URL).respond(json=grid())

    weather.hourly_forecasts([DENVER], start=NOON, end=NOON)

    request = points.calls.last.request
    assert request.url.path == "/points/39.7392,-104.9903"
    assert request.headers["User-Agent"] == "tests"
    assert request.headers["Accept"] == "application/geo+json"


def test_fetches_each_grid_cell_once_and_remembers_lookups(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    points = respx_mock.get(url__regex=POINTS).respond(json=load_json("nws/point_denver.json"))
    grid_route = respx_mock.get(GRID_URL).respond(json=grid())

    first = weather.hourly_forecasts([DENVER, NEAR_DENVER], start=NOON, end=TWO_PM)
    weather.hourly_forecasts([DENVER], start=NOON, end=TWO_PM)

    assert first[0].hours == first[1].hours
    assert [f.coordinate for f in first] == [DENVER, NEAR_DENVER]
    assert grid_route.call_count == 2  # Once per call, shared by both points.
    assert points.call_count == 2  # Once per point; the repeat comes from the cache.


def test_points_outside_coverage_have_no_forecast(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(url__regex=rf"{BASE_URL}/points/51.*").respond(
        404, json=load_json("nws/point_outside_coverage.json")
    )
    respx_mock.get(url__regex=rf"{BASE_URL}/points/39.*").respond(
        json=load_json("nws/point_denver.json")
    )
    respx_mock.get(GRID_URL).respond(json=grid())

    calgary, denver = weather.hourly_forecasts([CALGARY, DENVER], start=NOON, end=NOON)

    assert calgary.hours == ()
    assert len(denver.hours) == 1


def test_only_outside_points_need_no_grid_request(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(url__regex=POINTS).respond(404)

    assert weather.hourly_forecasts([CALGARY], start=NOON, end=NOON)[0].hours == ()


def test_failed_grid_cells_leave_their_points_empty(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    other_cell = {"properties": {"gridId": "CYS", "gridX": 1, "gridY": 2}}
    respx_mock.get(url__regex=rf"{BASE_URL}/points/41.*").respond(json=other_cell)
    respx_mock.get(url__regex=rf"{BASE_URL}/points/39.*").respond(
        json=load_json("nws/point_denver.json")
    )
    respx_mock.get(f"{BASE_URL}/gridpoints/CYS/1,2").respond(500)
    respx_mock.get(GRID_URL).respond(json=grid())
    cheyenne = Coordinate(lat=41.14, lng=-104.82)

    denver, cheyenne_forecast = weather.hourly_forecasts([DENVER, cheyenne], start=NOON, end=NOON)

    assert len(denver.hours) == 1
    assert cheyenne_forecast.hours == ()


def test_other_rejections_are_provider_errors(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(url__regex=POINTS).respond(400)

    with pytest.raises(ProviderError, match="HTTP 400"):
        weather.hourly_forecasts([DENVER], start=NOON, end=NOON)


def test_failed_lookups_leave_their_points_empty(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(url__regex=rf"{BASE_URL}/points/41.*").respond(400)
    respx_mock.get(url__regex=rf"{BASE_URL}/points/39.*").respond(
        json=load_json("nws/point_denver.json")
    )
    respx_mock.get(GRID_URL).respond(json=grid())

    denver, cheyenne = weather.hourly_forecasts(
        [DENVER, Coordinate(lat=41.14, lng=-104.82)], start=NOON, end=NOON
    )

    assert len(denver.hours) == 1
    assert cheyenne.hours == ()


def test_raises_when_no_grid_cell_can_be_fetched(
    weather: NwsWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(url__regex=POINTS).respond(json=load_json("nws/point_denver.json"))
    respx_mock.get(GRID_URL).respond(503)

    with pytest.raises(ProviderError):
        weather.hourly_forecasts([DENVER], start=NOON, end=NOON)


def test_converts_metres_per_second(weather: NwsWeather, respx_mock: respx.MockRouter) -> None:
    respx_mock.get(url__regex=POINTS).respond(json=load_json("nws/point_denver.json"))
    wind = {
        "uom": "wmoUnit:m_s-1",
        "values": [{"validTime": "2026-12-03T12:00:00+00:00/PT1H", "value": 10}],
    }
    respx_mock.get(GRID_URL).respond(json=grid(windSpeed=wind, windGust=None))

    (forecast,) = weather.hourly_forecasts([DENVER], start=NOON, end=NOON)

    assert forecast.hours[0].wind_mph == pytest.approx(22.37, abs=0.01)
    assert forecast.hours[0].gust_mph == forecast.hours[0].wind_mph


@pytest.mark.parametrize(
    ("layers", "message"),
    [
        ({"windSpeed": {"uom": "wmoUnit:knot", "values": []}}, "Unexpected NWS unit"),
        (
            {
                "snowfallAmount": {
                    "uom": "wmoUnit:mm",
                    "values": [{"validTime": "2026-12-03T12:00:00+00:00/R2/PT1H", "value": 0}],
                }
            },
            "Unrecognised NWS interval",
        ),
    ],
    ids=["unit", "interval"],
)
def test_rejects_grids_it_cannot_interpret(
    weather: NwsWeather, respx_mock: respx.MockRouter, layers: dict[str, Any], message: str
) -> None:
    respx_mock.get(url__regex=POINTS).respond(json=load_json("nws/point_denver.json"))
    respx_mock.get(GRID_URL).respond(json=grid(**layers))

    with pytest.raises(ProviderError, match=message):
        weather.hourly_forecasts([DENVER], start=NOON, end=NOON)


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        (datetime(2026, 12, 3, 12), datetime(2026, 12, 3, 13), "timezone-aware"),
        (TWO_PM, NOON, "ends before it starts"),
    ],
    ids=["naive", "reversed"],
)
def test_validates_forecast_window(
    weather: NwsWeather, start: datetime, end: datetime, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        weather.hourly_forecasts([DENVER], start=start, end=end)


def test_uses_the_default_cache_when_none_is_given(client: NwsClient) -> None:
    assert NwsWeather(client).forecast_horizon.days == 7
