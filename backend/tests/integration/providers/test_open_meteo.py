from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx

from apps.core.exceptions import ProviderError
from apps.core.geo import Coordinate
from apps.core.http.client import RetryPolicy
from apps.integrations.open_meteo.client import OpenMeteoClient
from apps.integrations.open_meteo.weather import OpenMeteoWeather
from tests.fixtures import load_json

BASE_URL = "https://open-meteo.test"
FORECAST_URL = f"{BASE_URL}/v1/forecast"

DENVER = Coordinate(lat=39.7392, lng=-104.9903)
SALT_LAKE_CITY = Coordinate(lat=40.7608, lng=-111.8910)
FIRST_HOUR = datetime.fromtimestamp(1796302800, UTC)


@pytest.fixture
def client() -> Iterator[OpenMeteoClient]:
    with OpenMeteoClient(base_url=BASE_URL, retry_policy=RetryPolicy(max_attempts=1)) as instance:
        yield instance


@pytest.fixture
def weather(client: OpenMeteoClient) -> OpenMeteoWeather:
    return OpenMeteoWeather(client)


def test_requests_hourly_data_in_imperial_units(
    weather: OpenMeteoWeather, respx_mock: respx.MockRouter
) -> None:
    route = respx_mock.get(FORECAST_URL).respond(
        json=load_json("open_meteo/forecast_two_locations.json")
    )

    weather.hourly_forecasts(
        [DENVER, SALT_LAKE_CITY],
        start=datetime(2026, 12, 3, 10, 25, tzinfo=UTC),
        end=datetime(2026, 12, 3, 12, 5, tzinfo=UTC),
    )

    params = route.calls.last.request.url.params
    assert params["latitude"] == "39.739,40.761"
    assert params["longitude"] == "-104.990,-111.891"
    assert params["hourly"] == "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"
    assert params["timeformat"] == "unixtime"
    # The window is widened to whole hours so both ends are covered.
    assert params["start_hour"] == "2026-12-03T10:00"
    assert params["end_hour"] == "2026-12-03T13:00"


def test_parses_forecasts_in_point_order(
    weather: OpenMeteoWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(FORECAST_URL).respond(json=load_json("open_meteo/forecast_two_locations.json"))

    denver, salt_lake = weather.hourly_forecasts(
        [DENVER, SALT_LAKE_CITY], start=FIRST_HOUR, end=FIRST_HOUR + timedelta(hours=2)
    )

    assert denver.coordinate == DENVER
    assert salt_lake.coordinate == SALT_LAKE_CITY
    first = denver.hours[0]
    assert first.time == FIRST_HOUR
    assert (first.wind_mph, first.gust_mph) == (13.2, 26.2)
    assert first.snow_in_per_hr == 0.303
    assert [hour.wind_mph for hour in salt_lake.hours] == [0.9, 2.7, 3.7]


def test_single_location_response_and_incomplete_hours(
    weather: OpenMeteoWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(FORECAST_URL).respond(
        json=load_json("open_meteo/forecast_single_location_with_gaps.json")
    )

    (forecast,) = weather.hourly_forecasts([DENVER], start=FIRST_HOUR, end=FIRST_HOUR)

    # The middle hour has no wind value and is dropped rather than treated as calm.
    assert [hour.time for hour in forecast.hours] == [FIRST_HOUR, FIRST_HOUR + timedelta(hours=2)]
    # Convective showers count as rain.
    assert forecast.hours[0].rain_in_per_hr == pytest.approx(0.091)


def test_splits_large_point_sets_into_batches(
    client: OpenMeteoClient, respx_mock: respx.MockRouter
) -> None:
    payload = load_json("open_meteo/forecast_two_locations.json")
    route = respx_mock.get(FORECAST_URL).respond(json=payload)
    weather = OpenMeteoWeather(client, points_per_request=2)

    forecasts = weather.hourly_forecasts(
        [DENVER, SALT_LAKE_CITY] * 3, start=FIRST_HOUR, end=FIRST_HOUR
    )

    assert route.call_count == 3
    assert [f.coordinate for f in forecasts] == [DENVER, SALT_LAKE_CITY] * 3


def test_rejects_mismatched_location_count(
    weather: OpenMeteoWeather, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(FORECAST_URL).respond(json=load_json("open_meteo/forecast_two_locations.json"))

    with pytest.raises(ProviderError, match="Expected forecasts for 3 points"):
        weather.hourly_forecasts([DENVER, SALT_LAKE_CITY, DENVER], start=FIRST_HOUR, end=FIRST_HOUR)


def test_rejects_misaligned_series(weather: OpenMeteoWeather, respx_mock: respx.MockRouter) -> None:
    payload = load_json("open_meteo/forecast_single_location_with_gaps.json")
    payload["hourly"]["rain"] = [0.1]
    respx_mock.get(FORECAST_URL).respond(json=payload)

    with pytest.raises(ProviderError, match="unexpected format"):
        weather.hourly_forecasts([DENVER], start=FIRST_HOUR, end=FIRST_HOUR)


@pytest.mark.parametrize(
    "body", [{"error": True, "reason": "Latitude must be in range"}, None], ids=["json", "empty"]
)
def test_error_responses_become_provider_errors(
    weather: OpenMeteoWeather, respx_mock: respx.MockRouter, body: object
) -> None:
    response = httpx.Response(400, json=body) if body else httpx.Response(400)
    respx_mock.get(FORECAST_URL).mock(return_value=response)

    with pytest.raises(ProviderError, match="HTTP 400"):
        weather.hourly_forecasts([DENVER], start=FIRST_HOUR, end=FIRST_HOUR)


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        (datetime(2026, 12, 3, 10), datetime(2026, 12, 3, 11), "timezone-aware"),
        (FIRST_HOUR, FIRST_HOUR - timedelta(hours=1), "ends before it starts"),
    ],
    ids=["naive", "reversed"],
)
def test_validates_forecast_window(
    weather: OpenMeteoWeather, start: datetime, end: datetime, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        weather.hourly_forecasts([DENVER], start=start, end=end)


def test_exposes_forecast_horizon(weather: OpenMeteoWeather) -> None:
    assert weather.forecast_horizon == timedelta(days=16)


def test_failed_batches_leave_their_points_without_forecasts(
    client: OpenMeteoClient, respx_mock: respx.MockRouter
) -> None:
    payload = load_json("open_meteo/forecast_two_locations.json")
    respx_mock.get(FORECAST_URL).mock(
        side_effect=[httpx.Response(200, json=payload), httpx.Response(503)]
    )
    weather = OpenMeteoWeather(client, points_per_request=2, max_concurrent_requests=1)

    forecasts = weather.hourly_forecasts(
        [DENVER, SALT_LAKE_CITY] * 2, start=FIRST_HOUR, end=FIRST_HOUR
    )

    assert [f.coordinate for f in forecasts] == [DENVER, SALT_LAKE_CITY] * 2
    assert [bool(f.hours) for f in forecasts] == [True, True, False, False]


def test_raises_when_every_batch_fails(
    client: OpenMeteoClient, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(FORECAST_URL).respond(503)
    weather = OpenMeteoWeather(client, points_per_request=1)

    with pytest.raises(ProviderError):
        weather.hourly_forecasts([DENVER, SALT_LAKE_CITY], start=FIRST_HOUR, end=FIRST_HOUR)
