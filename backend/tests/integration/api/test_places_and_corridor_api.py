from datetime import timedelta
from typing import Any

import pytest
from django.test import Client

from tests.fakes import NOW

PATH = [[-105.0, 39.7], [-105.0, 40.5]]


class TestPlaces:
    def test_returns_suggestions(self, client: Client) -> None:
        response = client.get("/api/v1/places/", {"q": "Denv", "limit": "3"})

        assert response.status_code == 200
        assert response.json() == [
            {"name": "Denver, CO, USA", "location": {"lat": 39.7385, "lng": -104.9849}}
        ]

    def test_short_queries_return_nothing(self, client: Client) -> None:
        assert client.get("/api/v1/places/", {"q": " d "}).json() == []

    @pytest.mark.parametrize("params", [{}, {"q": "Denver", "limit": 50}])
    def test_rejects_invalid_parameters(self, client: Client, params: dict[str, Any]) -> None:
        response = client.get("/api/v1/places/", params)

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "invalid_request"


class TestCorridorForecast:
    URL = "/api/v1/weather/corridor/"

    def post(self, client: Client, **changes: Any) -> Any:
        body: dict[str, Any] = {
            "paths": [PATH],
            "start_at": NOW.isoformat(),
            "hours": 4,
            "load_lbs": 45_000,
        }
        body.update(changes)
        return client.post(self.URL, data=body, content_type="application/json")

    def test_compresses_responses_for_clients_that_accept_it(self, client: Client) -> None:
        response = client.post(
            self.URL,
            data={"paths": [PATH], "start_at": NOW.isoformat(), "hours": 4, "load_lbs": 45_000},
            content_type="application/json",
            headers={"Accept-Encoding": "gzip"},
        )

        assert response.status_code == 200
        assert response["Content-Encoding"] == "gzip"

    def test_returns_frames_per_hour(self, client: Client) -> None:
        response = self.post(client)

        assert response.status_code == 200
        body = response.json()
        cell_count = len(body["cells"])
        assert cell_count > 0
        assert body["cell_size_degrees"] == 0.1
        assert len(body["times"]) == 5
        for series in ("level", "wind_mph", "rain_in_per_hr", "snow_in_per_hr"):
            frames = body["frames"][series]
            assert len(frames) == 5
            assert all(len(frame) == cell_count for frame in frames)
        # Cells along the path see 40 mph wind: Severe (3) for a 45,000 lb load.
        assert max(body["frames"]["level"][0]) == 3

    @pytest.mark.parametrize(
        "changes",
        [{"paths": []}, {"paths": [PATH] * 4}, {"hours": 49}, {"paths": [[[-105.0, 39.7]]]}],
        ids=["no-paths", "too-many-paths", "too-many-hours", "path-too-short"],
    )
    def test_rejects_invalid_requests(self, client: Client, changes: dict[str, Any]) -> None:
        response = self.post(client, **changes)

        assert response.status_code == 400

    def test_rejects_start_beyond_forecast_range(self, client: Client) -> None:
        response = self.post(client, start_at=(NOW + timedelta(days=20)).isoformat())

        assert response.status_code == 422
