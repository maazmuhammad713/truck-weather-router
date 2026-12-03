import json

from django.test import Client, RequestFactory

from apps.core.api.handlers import server_error


def test_health_reports_ok(client: Client) -> None:
    response = client.get("/api/v1/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_paths_return_json_404(client: Client) -> None:
    response = client.get("/api/v1/does-not-exist/")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_server_error_handler_returns_json() -> None:
    response = server_error(RequestFactory().get("/anything/"))

    assert response.status_code == 500
    assert json.loads(response.content)["error"]["code"] == "server_error"
