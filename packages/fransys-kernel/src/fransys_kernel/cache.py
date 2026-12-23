"""The one per-digest cache every derived result of a `Model` uses (model-0067)."""

import functools
from typing import Final, cast
lazy from collections.abc import Callable

# Results kept by each `digest_cached` builder, least recently used out first. Each entry keeps
# its whole `Model` alive, so the bound is also a bound on memory.
DIGEST_CACHE_SIZE: Final = 8


class DigestCached[M, T]:
    """A builder `M -> T`, called through a cache of its last `maxsize` results by digest.

    Equal digests give the identical result, each entry keeping its `Model` alive. An `M` with
    no `digest` (a `Draft.tables()` view, which hashes nothing) is built uncached, every call.
    """

    def __init__(self, build: Callable[[M], T], maxsize: int) -> None:
        """Wrap `build`, keeping its name and docstring."""
        self._build = build
        self._maxsize = maxsize
        # Least recently used first. A value keeps its argument alive: a digest may hold an `id`.
        self._kept: dict[str, tuple[M, T]] = {}
        self._builds = 0
        functools.update_wrapper(self, build)

    def __call__(self, model: M) -> T:
        """The result for `model.digest`: cached, or built now; a view with no digest: built now."""
        digest = getattr(model, "digest", None)
        if digest is None:
            return self._build(model)
        # Popped and put back, so the dict's order is the order of use. No Python code runs on a hit.
        kept = self._kept
        entry = kept.pop(digest, None)
        if entry is not None:
            kept[digest] = entry
            return entry[1]
        self._builds += 1
        result = self._build(model)
        kept[digest] = model, result
        if len(kept) > self._maxsize:
            del kept[next(iter(kept))]
        return result

    def cache_clear(self) -> None:
        """Forget every result and the build count: the next call of each digest builds again."""
        self._kept.clear()
        self._builds = 0

    @property
    def builds(self) -> int:
        """How many times the builder has run since the last `cache_clear`."""
        return self._builds


def digest_cached[M, T](maxsize: int) -> Callable[[Callable[[M], T]], DigestCached[M, T]]:
    """Decorate a builder `M -> T` so it is cached on `model.digest`, `maxsize` results kept."""
    return cast("Callable[[Callable[[M], T]], DigestCached[M, T]]", functools.partial(DigestCached, maxsize=maxsize))
