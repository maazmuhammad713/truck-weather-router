import pytest

from apps.core.api.errors import error_body, status_for
from apps.core.exceptions import (
    ApplicationError,
    InvalidInputError,
    NotFoundError,
    ProviderError,
    ProviderUnavailableError,
)


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (ApplicationError(), 400),
        (InvalidInputError(), 422),
        (NotFoundError(), 404),
        (ProviderError(provider="p"), 502),
        (ProviderUnavailableError(provider="p"), 503),
    ],
)
def test_status_for_maps_each_error_type(error: ApplicationError, expected_status: int) -> None:
    assert status_for(error) == expected_status


def test_errors_fall_back_to_default_message() -> None:
    error = InvalidInputError(details={"field": "load_lbs"})

    assert error.message == InvalidInputError.default_message
    assert str(error) == error.message
    assert error.details == {"field": "load_lbs"}


def test_error_body_shape() -> None:
    assert error_body("invalid_input", "Bad value.") == {
        "error": {"code": "invalid_input", "message": "Bad value.", "details": {}}
    }
