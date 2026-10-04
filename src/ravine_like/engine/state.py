"""The complete, immutable, serializable game state."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .entities import Player


class Phase(StrEnum):
    PLAYER_TURNS = "player_turns"
    GAME_OVER = "game_over"


class Status(StrEnum):
    IN_PROGRESS = "in_progress"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True)
class GameState:
    seed: int
    rng_state: tuple[int, ...]
    players: tuple[Player, ...]
    round: int = 1
    phase: Phase = Phase.PLAYER_TURNS
    status: Status = Status.IN_PROGRESS
    beacon: int = 0  # shared progress toward the win condition
    beacon_goal: int = 4
    max_rounds: int = 12
    active_events: tuple[str, ...] = ()
    pending_decisions: tuple[str, ...] = ()
    log: tuple[str, ...] = field(default=())

    def player(self, player_id: str) -> Player | None:
        return next((p for p in self.players if p.id == player_id), None)

    @property
    def current_player_id(self) -> str | None:
        """Players act in seat order; the first living player who has not yet acted is up."""
        if self.phase is not Phase.PLAYER_TURNS:
            return None
        return next((p.id for p in self.players if p.alive and not p.acted), None)
