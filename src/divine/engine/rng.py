"""Explicit, serializable randomness. No global ``random`` use anywhere else."""

from __future__ import annotations

import random
from collections.abc import Sequence


class GameRNG:
    """Seeded RNG whose internal state can be saved into and restored from a GameState."""

    def __init__(self, seed: int = 0, state: tuple[int, ...] | None = None) -> None:
        self._random = random.Random(seed)
        if state is not None:
            self._random.setstate((3, state, None))

    @property
    def state(self) -> tuple[int, ...]:
        return tuple(self._random.getstate()[1])

    def randrange(self, stop: int) -> int:
        return self._random.randrange(stop)

    def shuffled[T](self, items: Sequence[T]) -> list[T]:
        out = list(items)
        self._random.shuffle(out)
        return out

    def weighted_shuffled[T](self, items: Sequence[T], weights: Sequence[float]) -> list[T]:
        """Shuffle so that an item with twice the weight is twice as likely to come first
        (Efraimidis-Spirakis sampling without replacement). Weights must be positive."""
        keys = [self._random.random() ** (1 / w) for w in weights]
        order = sorted(range(len(items)), key=lambda i: -keys[i])
        return [items[i] for i in order]
