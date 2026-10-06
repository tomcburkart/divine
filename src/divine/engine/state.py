"""The complete, immutable, serializable game state."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .entities import Card, Gathering, Player, Project

MAX_PLAYERS = 8
MIN_DIFFICULTY = 0.0
MAX_DIFFICULTY = 10.0


class Phase(StrEnum):
    """CHOOSE characters once, then each day: NIGHT (event already resolved; waiting for the
    leader) → DAY → EVENING."""

    CHOOSE = "choose"
    NIGHT = "night"
    DAY = "day"
    EVENING = "evening"
    GAME_OVER = "game_over"


class Status(StrEnum):
    IN_PROGRESS = "in_progress"
    WON = "won"
    LOST = "lost"
    ENDED = "ended"  # the leader ended the game early


@dataclass(frozen=True)
class GameState:
    seed: int
    rng_state: tuple[int, ...]
    scenario_id: str
    players: tuple[Player, ...]  # seat order; seats never change after the game starts
    leader_id: str
    characters: tuple[str, ...] = ()  # perk id behind each face-down character card
    difficulty: float = 5.0  # 0-10, chosen before the game (see Settings.harm_weight)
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
    night_report: tuple[str, ...] = ()  # what tonight's blessings and event did
    gatherings: tuple[Gathering, ...] = ()  # today's results, shown until the next night
    log: tuple[str, ...] = ()  # shared by all players: never name a private card here

    def player(self, player_id: str) -> Player | None:
        return next((p for p in self.players if p.id == player_id), None)

    @property
    def awaiting_character(self) -> tuple[str, ...]:
        """Gods who still have to flip a character card."""
        if self.phase is not Phase.CHOOSE:
            return ()
        return tuple(p.id for p in self.players if p.character is None)

    def free_characters(self) -> list[int]:
        taken = {p.character for p in self.players}
        return [slot for slot in range(len(self.characters)) if slot not in taken]

    @property
    def awaiting_plan(self) -> tuple[str, ...]:
        """Gods who still have to lock in their sacrifice today."""
        if self.phase is not Phase.DAY:
            return ()
        return tuple(p.id for p in self.players if not p.mortal and p.plan is None)
