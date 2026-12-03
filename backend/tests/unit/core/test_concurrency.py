import threading

import pytest

from apps.core.concurrency import map_concurrently


def test_preserves_input_order() -> None:
    assert map_concurrently(lambda n: n * n, range(10), max_workers=4) == [n * n for n in range(10)]


@pytest.mark.parametrize("items", [[], [3]])
def test_handles_trivial_batches(items: list[int]) -> None:
    assert map_concurrently(lambda n: n + 1, items) == [n + 1 for n in items]


def test_runs_calls_in_parallel() -> None:
    # Both calls must be in flight at once to pass the barrier; serial execution times out.
    barrier = threading.Barrier(2, timeout=2)

    def wait(n: int) -> int:
        barrier.wait()
        return n

    assert map_concurrently(wait, [1, 2], max_workers=2) == [1, 2]


def test_propagates_exceptions() -> None:
    def fail_on_two(n: int) -> int:
        if n == 2:
            raise RuntimeError("boom")
        return n

    with pytest.raises(RuntimeError, match="boom"):
        map_concurrently(fail_on_two, [1, 2, 3])
