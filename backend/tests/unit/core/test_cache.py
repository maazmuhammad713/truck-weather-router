import pytest
from django.core.cache.backends.locmem import LocMemCache

from apps.core.cache import build_cache_key, get_or_compute


@pytest.fixture
def backend() -> LocMemCache:
    store = LocMemCache("tests", {})
    store.clear()
    return store


class TestBuildCacheKey:
    def test_is_stable_and_namespaced(self) -> None:
        key = build_cache_key("weather", 39.7, -104.9, "2026-12-03T10:00")

        assert key == build_cache_key("weather", 39.7, -104.9, "2026-12-03T10:00")
        assert key.startswith("weather:")

    def test_differs_when_parts_differ(self) -> None:
        assert build_cache_key("weather", 39.7) != build_cache_key("weather", 39.8)

    def test_ignores_mapping_key_order(self) -> None:
        assert build_cache_key("x", {"a": 1, "b": 2}) == build_cache_key("x", {"b": 2, "a": 1})


class TestGetOrCompute:
    def test_computes_once_then_serves_from_cache(self, backend: LocMemCache) -> None:
        calls: list[int] = []

        def compute() -> int:
            calls.append(1)
            return 42

        first = get_or_compute("k", compute, timeout_seconds=60, backend=backend)
        second = get_or_compute("k", compute, timeout_seconds=60, backend=backend)

        assert first == second == 42
        assert len(calls) == 1

    def test_cached_none_counts_as_hit(self, backend: LocMemCache) -> None:
        calls: list[int] = []

        def compute() -> None:
            calls.append(1)

        get_or_compute("none", compute, timeout_seconds=60, backend=backend)
        get_or_compute("none", compute, timeout_seconds=60, backend=backend)

        assert len(calls) == 1
