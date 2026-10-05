"""Run agents against the engine without any server."""

from __future__ import annotations

from collections.abc import Mapping

from .agents import PlayerAgent
from .engine import Game


def play_game(game: Game, agents: Mapping[str, PlayerAgent], max_steps: int = 10_000) -> Game:
    """Let every player who can act take turns round-robin, until the game ends or times out."""
    seats = [p.id for p in game.state.players]
    turn = 0
    for _ in range(max_steps):
        if game.is_over:
            break
        actors = [pid for pid in seats if game.legal_actions(pid)]
        if not actors:
            break
        pid = actors[turn % len(actors)]
        turn += 1
        game.step(pid, agents[pid].act(game.observe(pid), game.legal_actions(pid)))
    return game
