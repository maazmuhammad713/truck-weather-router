import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, ClassVar, Self

import httpx

from apps.core.exceptions import ApplicationError, ProviderError, ProviderUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Exponential backoff for transient failures: network errors and the statuses listed."""

    max_attempts: int = 3
    backoff_seconds: float = 0.5
    max_backoff_seconds: float = 4.0
    retry_on_status: frozenset[int] = field(
        default_factory=lambda: frozenset({429, 500, 502, 503, 504})
    )

    def delay_before(self, attempt: int) -> float:
        """Delay before retry number `attempt` (1-based)."""
        return min(self.max_backoff_seconds, self.backoff_seconds * 2.0 ** (attempt - 1))


class BaseHttpClient:
    """Transport shared by provider adapters.

    Owns connection pooling, timeouts, retries, logging and the translation of transport
    failures into `ProviderError`s, so adapters only build requests and parse payloads.
    Subclasses set `provider_name` and may override `error_for_response` to map
    provider-specific error payloads onto domain errors.
    """

    provider_name: ClassVar[str]

    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: float = 10.0,
        headers: Mapping[str, str] | None = None,
        retry_policy: RetryPolicy | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout_seconds,
            headers={"Accept": "application/json", **(headers or {})},
        )
        self._retry_policy = retry_policy or RetryPolicy()
        self._sleep = sleep

    def get_json(self, path: str, *, params: Mapping[str, Any] | None = None) -> Any:
        return self._request_json("GET", path, params=params)

    def post_json(self, path: str, *, json: Any, params: Mapping[str, Any] | None = None) -> Any:
        return self._request_json("POST", path, json=json, params=params)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def error_for_response(self, response: httpx.Response) -> ApplicationError:
        """Translate a non-retryable error response. Override for provider error codes."""
        return ProviderError(
            f"{self.provider_name} rejected the request (HTTP {response.status_code}).",
            provider=self.provider_name,
            details={"status": response.status_code},
        )

    def _request_json(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self._send(method, path, **kwargs)
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError(
                f"{self.provider_name} returned a response that is not valid JSON.",
                provider=self.provider_name,
            ) from exc

    def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        policy = self._retry_policy
        attempt = 1
        while True:
            started = time.perf_counter()
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                self._log_attempt(method, path, attempt, started, outcome=type(exc).__name__)
                if attempt >= policy.max_attempts:
                    raise ProviderUnavailableError(provider=self.provider_name) from exc
                self._sleep(policy.delay_before(attempt))
                attempt += 1
                continue

            self._log_attempt(method, path, attempt, started, outcome=str(response.status_code))
            if response.status_code in policy.retry_on_status:
                if attempt >= policy.max_attempts:
                    raise ProviderUnavailableError(
                        provider=self.provider_name, details={"status": response.status_code}
                    )
                self._sleep(self._retry_delay(response, attempt))
                attempt += 1
                continue
            if response.is_error:
                raise self.error_for_response(response)
            return response

    def _retry_delay(self, response: httpx.Response, attempt: int) -> float:
        policy = self._retry_policy
        retry_after = response.headers.get("Retry-After", "")
        if retry_after.isdigit():
            return min(float(retry_after), policy.max_backoff_seconds)
        return policy.delay_before(attempt)

    def _log_attempt(
        self, method: str, path: str, attempt: int, started: float, *, outcome: str
    ) -> None:
        # Only the path is logged: query strings may carry credentials.
        logger.info(
            "%s %s %s -> %s in %.0f ms (attempt %d)",
            self.provider_name,
            method,
            path,
            outcome,
            (time.perf_counter() - started) * 1000,
            attempt,
        )
