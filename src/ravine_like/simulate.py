"""Run agents against the engine without any server."""

from __future__ import annotations

from collections.abc import Mapping

from .agents import PlayerAgent
from .engine import Game


def play_game(game: Game, agents: Mapping[str, PlayerAgent], max_steps: int = 10_000) -> Game:
    for _ in range(max_steps):
        pid = game.state.current_player_id
        if game.is_over or pid is None:
            break
        game.step(pid, agents[pid].act(game.observe(pid), game.legal_actions(pid)))
    return game
