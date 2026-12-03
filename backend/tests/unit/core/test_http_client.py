from collections.abc import Iterator

import httpx
import pytest
import respx

from apps.core.exceptions import (
    ApplicationError,
    NotFoundError,
    ProviderError,
    ProviderUnavailableError,
)
from apps.core.http.client import BaseHttpClient, RetryPolicy

BASE_URL = "https://provider.test"


class ExampleClient(BaseHttpClient):
    provider_name = "example"


class ClientWithCustomErrors(BaseHttpClient):
    provider_name = "custom"

    def error_for_response(self, response: httpx.Response) -> ApplicationError:
        if response.status_code == 404:
            return NotFoundError("Nothing there.")
        return super().error_for_response(response)


@pytest.fixture
def sleeps() -> list[float]:
    return []


@pytest.fixture
def client(sleeps: list[float]) -> Iterator[ExampleClient]:
    with ExampleClient(
        base_url=BASE_URL,
        retry_policy=RetryPolicy(max_attempts=3, backoff_seconds=0.5, max_backoff_seconds=4.0),
        sleep=sleeps.append,
    ) as instance:
        yield instance


class TestRetryPolicy:
    def test_backoff_doubles_per_attempt(self) -> None:
        policy = RetryPolicy(backoff_seconds=0.5, max_backoff_seconds=10.0)

        assert [policy.delay_before(n) for n in (1, 2, 3)] == [0.5, 1.0, 2.0]

    def test_backoff_is_capped(self) -> None:
        policy = RetryPolicy(backoff_seconds=1.0, max_backoff_seconds=3.0)

        assert policy.delay_before(5) == 3.0


class TestSuccessfulRequests:
    def test_get_json_sends_params_and_returns_payload(
        self, client: ExampleClient, respx_mock: respx.MockRouter
    ) -> None:
        route = respx_mock.get(f"{BASE_URL}/items", params={"q": "denver"}).respond(
            json={"items": [1, 2]}
        )

        assert client.get_json("/items", params={"q": "denver"}) == {"items": [1, 2]}
        assert route.call_count == 1

    def test_post_json_sends_body(
        self, client: ExampleClient, respx_mock: respx.MockRouter
    ) -> None:
        route = respx_mock.post(f"{BASE_URL}/items", json={"a": 1}).respond(json={"ok": True})

        assert client.post_json("/items", json={"a": 1}) == {"ok": True}
        assert route.called


class TestRetries:
    def test_retries_transient_status_then_succeeds(
        self, client: ExampleClient, respx_mock: respx.MockRouter, sleeps: list[float]
    ) -> None:
        respx_mock.get(f"{BASE_URL}/flaky").mock(
            side_effect=[httpx.Response(503), httpx.Response(200, json={"ok": True})]
        )

        assert client.get_json("/flaky") == {"ok": True}
        assert sleeps == [0.5]

    def test_gives_up_after_max_attempts(
        self, client: ExampleClient, respx_mock: respx.MockRouter, sleeps: list[float]
    ) -> None:
        route = respx_mock.get(f"{BASE_URL}/down").respond(502)

        with pytest.raises(ProviderUnavailableError) as raised:
            client.get_json("/down")

        assert route.call_count == 3
        assert sleeps == [0.5, 1.0]
        assert raised.value.provider == "example"
        assert raised.value.details == {"status": 502}

    @pytest.mark.parametrize(("header", "expected_delay"), [("2", 2.0), ("30", 4.0)])
    def test_honours_retry_after_within_cap(
        self,
        client: ExampleClient,
        respx_mock: respx.MockRouter,
        sleeps: list[float],
        header: str,
        expected_delay: float,
    ) -> None:
        respx_mock.get(f"{BASE_URL}/limited").mock(
            side_effect=[
                httpx.Response(429, headers={"Retry-After": header}),
                httpx.Response(200, json={}),
            ]
        )

        client.get_json("/limited")

        assert sleeps == [expected_delay]

    def test_retries_network_errors(
        self, client: ExampleClient, respx_mock: respx.MockRouter, sleeps: list[float]
    ) -> None:
        route = respx_mock.get(f"{BASE_URL}/unreachable").mock(
            side_effect=httpx.ConnectError("connection refused")
        )

        with pytest.raises(ProviderUnavailableError):
            client.get_json("/unreachable")

        assert route.call_count == 3
        assert sleeps == [0.5, 1.0]

    def test_recovers_after_timeout(
        self, client: ExampleClient, respx_mock: respx.MockRouter
    ) -> None:
        respx_mock.get(f"{BASE_URL}/slow").mock(
            side_effect=[httpx.ReadTimeout("timed out"), httpx.Response(200, json=[])]
        )

        assert client.get_json("/slow") == []


class TestErrorResponses:
    def test_client_errors_are_not_retried(
        self, client: ExampleClient, respx_mock: respx.MockRouter, sleeps: list[float]
    ) -> None:
        route = respx_mock.get(f"{BASE_URL}/bad").respond(400, json={"error": "bad"})

        with pytest.raises(ProviderError) as raised:
            client.get_json("/bad")

        assert type(raised.value) is ProviderError
        assert raised.value.details == {"status": 400}
        assert route.call_count == 1
        assert sleeps == []

    def test_subclass_can_map_error_responses(self, respx_mock: respx.MockRouter) -> None:
        respx_mock.get(f"{BASE_URL}/missing").respond(404)

        with ClientWithCustomErrors(base_url=BASE_URL) as custom, pytest.raises(NotFoundError):
            custom.get_json("/missing")

    def test_invalid_json_raises_provider_error(
        self, client: ExampleClient, respx_mock: respx.MockRouter
    ) -> None:
        respx_mock.get(f"{BASE_URL}/html").respond(200, text="<html>oops</html>")

        with pytest.raises(ProviderError, match="not valid JSON"):
            client.get_json("/html")
