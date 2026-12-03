import pytest
from django.test import Client
from pytest_django.fixtures import Settings

pytestmark = pytest.mark.urls("tests.integration.api.error_urls")


@pytest.mark.parametrize(
    ("url", "status", "code"),
    [
        ("/invalid-input/", 422, "invalid_input"),
        ("/not-found/", 404, "not_found"),
        ("/provider-error/", 502, "provider_error"),
        ("/provider-unavailable/", 503, "provider_unavailable"),
        ("/http404/", 404, "not_found"),
        ("/forbidden/", 403, "permission_denied"),
    ],
)
def test_errors_use_the_common_envelope(client: Client, url: str, status: int, code: str) -> None:
    response = client.get(url)

    assert response.status_code == status
    body = response.json()["error"]
    assert body["code"] == code
    assert body["message"]
    assert isinstance(body["details"], dict)


def test_application_error_details_are_returned(client: Client) -> None:
    body = client.get("/invalid-input/").json()["error"]

    assert body["message"] == "Departure is in the past."
    assert body["details"] == {"field": "departure_at"}


def test_validation_errors_list_offending_fields(client: Client) -> None:
    response = client.post("/validate/", data={}, content_type="application/json")

    assert response.status_code == 400
    body = response.json()["error"]
    assert body["code"] == "invalid_request"
    assert set(body["details"]) == {"name"}


def test_framework_errors_keep_their_code(client: Client) -> None:
    response = client.get("/validate/")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_unhandled_errors_are_hidden_from_clients(client: Client) -> None:
    response = client.get("/unhandled/")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "server_error",
            "message": "An unexpected error occurred.",
            "details": {},
        }
    }


def test_unhandled_errors_propagate_in_debug(client: Client, settings: Settings) -> None:
    settings.DEBUG = True

    with pytest.raises(RuntimeError, match="bug"):
        client.get("/unhandled/")
