from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

DEFAULT_MAX_WORKERS = 8


def map_concurrently[T, R](
    fn: Callable[[T], R],
    items: Iterable[T],
    *,
    max_workers: int = DEFAULT_MAX_WORKERS,
) -> list[R]:
    """Apply `fn` to every item on a bounded thread pool and return results in input order.

    Meant for I/O-bound work such as provider calls. If any call raises, the first
    exception (in input order) propagates once the pool has finished.
    """
    batch = list(items)
    if len(batch) <= 1:
        return [fn(item) for item in batch]
    with ThreadPoolExecutor(max_workers=min(max_workers, len(batch))) as pool:
        return list(pool.map(fn, batch))
