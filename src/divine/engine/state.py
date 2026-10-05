"""The complete, immutable, serializable game state."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .entities import Card, Player, Project

MAX_PLAYERS = 8


class Phase(StrEnum):
    """Night has no phase of its own: it resolves instantly and leaves the game in DAY."""

    DAY = "day"
    EVENING = "evening"
    GAME_OVER = "game_over"


class Status(StrEnum):
    IN_PROGRESS = "in_progress"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True)
class GameState:
    seed: int
    rng_state: tuple[int, ...]
    scenario_id: str
    players: tuple[Player, ...]  # seat order; seats never change after the game starts
    leader_id: str
    day: int = 1
    phase: Phase = Phase.DAY
    status: Status = Status.IN_PROGRESS
    deck: tuple[Card, ...] = ()
    discard: tuple[Card, ...] = ()
    event_deck: tuple[str, ...] = ()
    event_discard: tuple[str, ...] = ()
    loot: tuple[Card, ...] = ()  # former hands of gods who turned mortal; public
    project: Project | None = None
    completed_projects: tuple[str, ...] = ()
    last_event: str | None = None
    log: tuple[str, ...] = ()  # shared by all players: never name a private card here

    def player(self, player_id: str) -> Player | None:
        return next((p for p in self.players if p.id == player_id), None)

    @property
    def awaiting_plan(self) -> tuple[str, ...]:
        """Gods who still have to lock in their sacrifice today."""
        if self.phase is not Phase.DAY:
            return ()
        return tuple(p.id for p in self.players if not p.mortal and p.plan is None)
