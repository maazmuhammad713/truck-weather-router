import pytest
from django.test import override_settings

from apps.core.checks import check_cors_origins


@pytest.mark.parametrize(
    ("origins", "expected"),
    [
        ([], ["core.W001"]),
        (["http://app.example.com"], ["core.W002"]),
        (["https://app.example.com"], []),
    ],
    ids=["empty", "plain-http", "https"],
)
def test_cors_origins_must_be_listed_and_secure(origins: list[str], expected: list[str]) -> None:
    with override_settings(CORS_ALLOWED_ORIGINS=origins):
        assert [message.id for message in check_cors_origins(None)] == expected
