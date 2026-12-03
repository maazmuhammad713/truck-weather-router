import json

from django.test import Client, RequestFactory
from django.urls import reverse

from apps.core.api.handlers import server_error
from apps.core.middleware import HEALTH_PATH


def test_health_reports_ok(client: Client) -> None:
    response = client.get("/api/v1/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_middleware_and_router_agree_on_the_health_path() -> None:
    assert reverse("core:health") == HEALTH_PATH


def test_health_answers_probes_that_use_an_internal_address(client: Client) -> None:
    response = client.get("/api/v1/health/", headers={"Host": "10.0.0.7:8000"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_other_paths_still_validate_the_host(client: Client) -> None:
    response = client.get("/api/v1/places/", {"q": "Denver"}, headers={"Host": "10.0.0.7:8000"})

    assert response.status_code == 400


def test_health_only_short_circuits_reads(client: Client) -> None:
    assert client.post("/api/v1/health/").status_code == 405


def test_unknown_paths_return_json_404(client: Client) -> None:
    response = client.get("/api/v1/does-not-exist/")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_server_error_handler_returns_json() -> None:
    response = server_error(RequestFactory().get("/anything/"))

    assert response.status_code == 500
    assert json.loads(response.content)["error"]["code"] == "server_error"
