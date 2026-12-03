import hashlib
import json
from collections.abc import Callable
from typing import cast

from django.core.cache import cache as default_cache
from django.core.cache.backends.base import BaseCache

_MISSING = object()


def build_cache_key(namespace: str, *parts: object) -> str:
    """Stable, backend-safe key: a readable namespace plus a digest of the parts.

    Parts must be JSON-serialisable (or have a meaningful `str`), and equal values must
    serialise identically, so round floats before passing them in.
    """
    payload = json.dumps(parts, sort_keys=True, default=str, separators=(",", ":"))
    digest = hashlib.blake2b(payload.encode(), digest_size=16).hexdigest()
    return f"{namespace}:{digest}"


def get_or_compute[T](
    key: str,
    compute: Callable[[], T],
    *,
    timeout_seconds: int,
    backend: BaseCache | None = None,
) -> T:
    """Return the cached value for `key`, computing and storing it on a miss.

    Unlike `BaseCache.get_or_set`, a cached `None` counts as a hit.
    """
    store = backend if backend is not None else default_cache
    cached = store.get(key, _MISSING)
    if cached is not _MISSING:
        return cast(T, cached)
    value = compute()
    store.set(key, value, timeout_seconds)
    return value
