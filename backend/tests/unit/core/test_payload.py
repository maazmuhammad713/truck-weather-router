import pytest

from apps.core.exceptions import ProviderError
from apps.core.http.payload import ProviderPayload, parse_payload


class Item(ProviderPayload):
    name: str
    size: int


def test_parses_matching_payload_and_ignores_extra_fields() -> None:
    item = parse_payload(Item, {"name": "a", "size": 2, "unused": True}, provider="p")

    assert item == Item(name="a", size=2)


def test_parses_container_schemas() -> None:
    items = parse_payload(list[Item], [{"name": "a", "size": 1}], provider="p")

    assert items == [Item(name="a", size=1)]


def test_mismatched_payload_is_a_provider_error() -> None:
    with pytest.raises(ProviderError, match="unexpected format") as raised:
        parse_payload(Item, {"name": "a"}, provider="routing")

    assert raised.value.provider == "routing"


def test_payloads_are_immutable() -> None:
    item = Item(name="a", size=1)

    with pytest.raises(ValueError, match="frozen"):
        setattr(item, "size", 2)  # noqa: B010
