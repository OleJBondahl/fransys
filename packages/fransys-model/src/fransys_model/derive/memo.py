"""A derive query cached per model digest and per argument (O25).

The overview engine reads each unit's level, its folds and its boxes' text for several views. `Memo`
builds each once per digest and argument; two models with an equal digest share the result.
"""

import functools
from typing import Concatenate
lazy from collections.abc import Callable

from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
lazy from fransys_model.kernel import Model

__all__ = ["Memo"]


class Memo[**A, T]:
    """A builder `(Model, *args) -> T`, built once for each digest and `args`."""

    def __init__(self, build: Callable[Concatenate[Model, A], T]) -> None:
        """Wrap `build`, keeping its name and docstring."""
        self._tables = digest_cached(DIGEST_CACHE_SIZE)(lambda model: functools.cache(lambda key: build(model, *key[0], **dict(key[1]))))
        functools.update_wrapper(self, build)

    def __call__(self, model: Model, *args: A.args, **kwargs: A.kwargs) -> T:
        """The result for `model` and `args`: held, or built now (an error is not held)."""
        return self._tables(model)((args, frozenset(kwargs.items())))

    def cache_clear(self) -> None:
        """Forget every result: the next call of each digest builds again."""
        self._tables.cache_clear()
