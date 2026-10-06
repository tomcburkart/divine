"""Game facade: the only object frontends, servers and agents need."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import rules
from .actions import Action
from .scenario import Scenario
from .state import GameState, Status
from .views import player_view


@dataclass(frozen=True)
class Observation:
    """What one player is allowed to see, as a JSON-safe dict (see ``views.player_view``)."""

    player_id: str
    view: dict[str, Any]


class Game:
    def __init__(
        self,
        players: list[tuple[str, str]],
        scenario: Scenario,
        seed: int = 0,
        difficulty: float | None = None,
    ) -> None:
        """``players`` is a list of ``(player_id, display_name)`` in seat order;
        ``difficulty`` (0-10) defaults to the scenario's."""
        self.scenario = scenario
        self.state = rules.new_game(scenario, players, seed, difficulty)
        self.history: list[tuple[str, Action]] = []

    @classmethod
    def from_state(cls, state: GameState, scenario: Scenario) -> Game:
        if state.scenario_id != scenario.id:
            raise ValueError(f"state is for scenario {state.scenario_id!r}, not {scenario.id!r}")
        game = cls.__new__(cls)
        game.scenario = scenario
        game.state = state
        game.history = []
        return game

    @property
    def is_over(self) -> bool:
        return self.state.status is not Status.IN_PROGRESS

    def legal_actions(self, player_id: str) -> list[Action]:
        return rules.legal_actions(self.scenario, self.state, player_id)

    def observe(self, player_id: str) -> Observation:
        return Observation(player_id, player_view(self.scenario, self.state, player_id))

    def step(self, player_id: str, action: Action) -> GameState:
        """Apply an action. Raises ``InvalidAction`` and leaves state untouched if illegal."""
        self.state = rules.step(self.scenario, self.state, player_id, action)
        self.history.append((player_id, action))
        return self.state

    @classmethod
    def replay(
        cls,
        players: list[tuple[str, str]],
        scenario: Scenario,
        seed: int,
        actions: list[tuple[str, Action]],
        difficulty: float | None = None,
    ) -> Game:
        game = cls(players, scenario, seed, difficulty)
        for pid, action in actions:
            game.step(pid, action)
        return game
