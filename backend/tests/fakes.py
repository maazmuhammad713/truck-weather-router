"""In-memory providers for testing services without HTTP."""

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from apps.core.geo import Coordinate, cumulative_miles
from apps.core.timeutils import ceil_hour, floor_hour
from apps.integrations.ports.geocoding import Place
from apps.integrations.ports.routing import Route, RouteNotFoundError, RouteRequest
from apps.integrations.ports.weather import HourlyWeather, LocationForecast

NOW = datetime.fromisoformat("2026-12-03T12:00:00+00:00")

WeatherFunction = Callable[[Coordinate, datetime], HourlyWeather]


def make_route(*points: tuple[float, float], speed_mph: float = 60.0) -> Route:
    """A route through `(lat, lng)` points driven at a constant speed."""
    geometry = tuple(Coordinate(lat=lat, lng=lng) for lat, lng in points)
    miles = cumulative_miles(geometry)
    elapsed = tuple(m / speed_mph * 3600 for m in miles)
    return Route(
        geometry=geometry,
        elapsed_seconds=elapsed,
        distance_miles=miles[-1],
        duration_seconds=elapsed[-1],
    )


def weather(
    at: datetime, *, wind: float = 5.0, rain: float = 0.0, snow: float = 0.0
) -> HourlyWeather:
    return HourlyWeather(
        time=at, wind_mph=wind, gust_mph=wind * 1.5, rain_in_per_hr=rain, snow_in_per_hr=snow
    )


def calm(_: Coordinate, at: datetime) -> HourlyWeather:
    return weather(at)


def windy_where(condition: Callable[[Coordinate], bool], *, wind: float) -> WeatherFunction:
    def weather_at(point: Coordinate, at: datetime) -> HourlyWeather:
        return weather(at, wind=wind if condition(point) else 5.0)

    return weather_at


def windy_north_of(latitude: float, *, wind: float) -> WeatherFunction:
    return windy_where(lambda point: point.lat > latitude, wind=wind)


def windy_west_of(longitude: float, *, wind: float) -> WeatherFunction:
    return windy_where(lambda point: point.lng < longitude, wind=wind)


class FakeRoutingProvider:
    def __init__(
        self,
        routes: Sequence[Route],
        *,
        via_route: Callable[[Coordinate], Route] | None = None,
    ):
        self._routes = list(routes)
        self._via_route = via_route
        self.requests: list[RouteRequest] = []

    def routes(self, request: RouteRequest) -> list[Route]:
        self.requests.append(request)
        if request.via:
            if self._via_route is None:
                raise RouteNotFoundError()
            return [self._via_route(request.via[0])]
        if not self._routes:
            raise RouteNotFoundError()
        return self._routes[: request.alternatives]


class FakeWeatherProvider:
    forecast_horizon = timedelta(days=16)

    def __init__(self, weather_at: WeatherFunction = calm, *, available: bool = True):
        self._weather_at = weather_at
        self._available = available
        self.calls: list[tuple[int, datetime, datetime]] = []

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        self.calls.append((len(points), start, end))
        first, last = floor_hour(start), ceil_hour(end)
        hours = int((last - first) / timedelta(hours=1)) + 1
        times = [first + timedelta(hours=h) for h in range(hours)] if self._available else []
        return [
            LocationForecast(
                coordinate=point, hours=tuple(self._weather_at(point, t) for t in times)
            )
            for point in points
        ]


class FakeGeocodingProvider:
    def __init__(self, places: Sequence[Place]):
        self._places = list(places)
        self.queries: list[tuple[str, int]] = []

    def search(self, text: str, *, limit: int) -> list[Place]:
        self.queries.append((text, limit))
        return self._places[:limit]

    def autocomplete(self, text: str, *, limit: int) -> list[Place]:
        return self.search(text, limit=limit)
