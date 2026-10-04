"""Game facade: the only object frontends, servers and agents need."""

from __future__ import annotations

from dataclasses import dataclass

from . import rules
from .actions import Action
from .rng import GameRNG
from .state import GameState, Status


@dataclass(frozen=True)
class Observation:
    """What one player is allowed to see. Currently equal to the full state."""

    player_id: str
    state: GameState


class Game:
    def __init__(self, players: list[tuple[str, str]], seed: int = 0) -> None:
        """``players`` is a list of ``(player_id, display_name)`` in seat order."""
        if not players:
            raise ValueError("a game needs at least one player")
        if len({pid for pid, _ in players}) != len(players):
            raise ValueError("duplicate player ids")
        from .entities import Player

        self.state = GameState(
            seed=seed,
            rng_state=GameRNG(seed).state,
            players=tuple(Player(id=pid, name=name) for pid, name in players),
        )
        self.history: list[tuple[str, Action]] = []

    @classmethod
    def from_state(cls, state: GameState) -> Game:
        game = cls.__new__(cls)
        game.state = state
        game.history = []
        return game

    @property
    def is_over(self) -> bool:
        return self.state.status is not Status.IN_PROGRESS

    def legal_actions(self, player_id: str) -> list[Action]:
        return rules.legal_actions(self.state, player_id)

    def observe(self, player_id: str) -> Observation:
        return Observation(player_id, self.state)

    def step(self, player_id: str, action: Action) -> GameState:
        """Apply an action. Raises ``InvalidAction`` and leaves state untouched if illegal."""
        self.state = rules.step(self.state, player_id, action)
        self.history.append((player_id, action))
        return self.state

    @classmethod
    def replay(
        cls, players: list[tuple[str, str]], seed: int, actions: list[tuple[str, Action]]
    ) -> Game:
        game = cls(players, seed)
        for pid, action in actions:
            game.step(pid, action)
        return game
