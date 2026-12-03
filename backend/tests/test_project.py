from django.core.management import call_command
from django.test import Client


def test_system_checks_pass() -> None:
    call_command("check", fail_level="WARNING")


def test_openapi_schema_is_served(client: Client) -> None:
    response = client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Truck Weather Router API"
