"""Composable rules: validation, transitions, end-of-round and end-of-game checks."""

from __future__ import annotations

from dataclasses import replace

from .actions import Action, Fortify, Gather, Rest, Share
from .entities import Player
from .events import draw_event
from .rng import GameRNG
from .state import GameState, Phase, Status

MAX_HEALTH = 3
FORTIFY_COST = 2


class InvalidAction(ValueError):
    """Raised when an action is not legal; the state is never mutated."""


def legal_actions(state: GameState, player_id: str) -> list[Action]:
    if state.phase is not Phase.PLAYER_TURNS or state.current_player_id != player_id:
        return []
    me = state.player(player_id)
    if me is None:
        return []
    actions: list[Action] = [Gather(), Rest()]
    if me.supplies >= FORTIFY_COST:
        actions.append(Fortify())
    if me.supplies >= 1:
        actions.extend(Share(p.id) for p in state.players if p.id != me.id and p.alive)
    return actions


def validate(state: GameState, player_id: str, action: Action) -> None:
    if state.phase is Phase.GAME_OVER:
        raise InvalidAction("game is over")
    if state.current_player_id != player_id:
        raise InvalidAction("not your turn")
    if action not in legal_actions(state, player_id):
        raise InvalidAction(f"illegal action: {action}")


def _update(state: GameState, player: Player, **changes: object) -> GameState:
    players = tuple(replace(player, **changes) if p.id == player.id else p for p in state.players)  # type: ignore[arg-type]
    return replace(state, players=players)


def apply_action(state: GameState, player_id: str, action: Action, rng: GameRNG) -> GameState:
    me = state.player(player_id)
    assert me is not None
    log = f"{me.name}: {action.kind}"
    match action:
        case Gather():
            found = rng.randint(0, 2)
            state = _update(state, me, supplies=me.supplies + found, acted=True)
            log += f" (+{found})"
        case Fortify():
            state = _update(state, me, supplies=me.supplies - FORTIFY_COST, acted=True)
            state = replace(state, beacon=state.beacon + 1)
        case Share(target=target):
            state = _update(state, me, supplies=me.supplies - 1, acted=True)
            other = state.player(target)
            assert other is not None
            state = _update(state, other, supplies=other.supplies + 1)
        case Rest():
            state = _update(state, me, health=min(MAX_HEALTH, me.health + 1), acted=True)
        case _:
            raise InvalidAction(f"unknown action: {action}")
    return replace(state, log=(*state.log, log))


def end_of_round(state: GameState, rng: GameRNG) -> GameState:
    """Upkeep: everyone eats, a random event strikes, the round counter advances."""
    event = draw_event(rng)
    players: list[Player] = []
    for p in state.players:
        if not p.alive:
            players.append(p)
            continue
        supplies, health = p.supplies, p.health
        if supplies > 0:
            supplies -= 1
        else:
            health -= 1
        if event == "cold_snap":
            health -= 1
        elif event == "scavengers":
            supplies = max(0, supplies - 1)
        players.append(replace(p, supplies=supplies, health=max(0, health), acted=False))
    return replace(
        state,
        players=tuple(players),
        round=state.round + 1,
        active_events=(event,),
        log=(*state.log, f"Round {state.round} ended: {event}"),
    )


def check_game_over(state: GameState) -> GameState:
    if state.beacon >= state.beacon_goal:
        return replace(state, status=Status.WON, phase=Phase.GAME_OVER)
    if not any(p.alive for p in state.players) or state.round > state.max_rounds:
        return replace(state, status=Status.LOST, phase=Phase.GAME_OVER)
    return state


def step(state: GameState, player_id: str, action: Action) -> GameState:
    """Pure transition: validate, apply, then resolve round end / game end if needed."""
    validate(state, player_id, action)
    rng = GameRNG(state.seed, state.rng_state)
    new = apply_action(state, player_id, action, rng)
    new = check_game_over(new)
    if new.phase is Phase.PLAYER_TURNS and new.current_player_id is None:
        new = check_game_over(end_of_round(new, rng))
    return replace(new, rng_state=rng.state)
