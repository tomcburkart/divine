"""Composable rules: setup, legality, and the night → day → evening cycle.

Every function takes the scenario explicitly and returns a new state; nothing is mutated.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

from .actions import (
    AbandonProject,
    Action,
    Apotheosis,
    Consume,
    EndEvening,
    GiveCard,
    Pledge,
    Sacrifice,
    SetLeader,
    StartProject,
    TakeLoot,
    Unpledge,
)
from .entities import Card, Player, Project
from .entities import Pledge as PledgeEntry
from .rng import GameRNG
from .scenario import CardKind, EventDef, PerkDef, Scenario
from .state import MAX_PLAYERS, GameState, Phase, Status


class InvalidAction(ValueError):
    """Raised when an action is not legal; the state is never mutated."""


# --- Helpers -------------------------------------------------------------------------------


def _get(state: GameState, player_id: str) -> Player:
    player = state.player(player_id)
    assert player is not None, player_id
    return player


def _put(state: GameState, player: Player) -> GameState:
    return replace(state, players=tuple(player if p.id == player.id else p for p in state.players))


def _log(state: GameState, *lines: str) -> GameState:
    return replace(state, log=(*state.log, *lines))


def _without(cards: tuple[Card, ...], uid: int) -> tuple[Card, ...]:
    return tuple(c for c in cards if c.uid != uid)


def _find(cards: tuple[Card, ...], uid: int) -> Card:
    return next(c for c in cards if c.uid == uid)


def _perk(scenario: Scenario, player: Player) -> PerkDef | None:
    return scenario.perk(player.perk)


def describe(scenario: Scenario, card: Card) -> str:
    """Card name for the shared log; private cards only reveal their kind."""
    d = scenario.card(card.def_id)
    return f"a hidden {d.kind}" if d.private else d.name


def _describe_all(scenario: Scenario, cards: list[Card]) -> str:
    return ", ".join(describe(scenario, c) for c in cards) if cards else "nothing"


def _draw(state: GameState, rng: GameRNG) -> tuple[GameState, Card | None]:
    """Draw from the resource deck, reshuffling the discard pile into it when empty."""
    if not state.deck:
        if not state.discard:
            return state, None
        state = replace(state, deck=tuple(rng.shuffled(state.discard)), discard=())
        state = _log(state, "The discard pile was shuffled into a new deck.")
    return replace(state, deck=state.deck[1:]), state.deck[0]


def _draw_event(state: GameState, rng: GameRNG) -> tuple[GameState, str | None]:
    if not state.event_deck:
        if not state.event_discard:
            return state, None
        reshuffled = tuple(rng.shuffled(state.event_discard))
        state = replace(state, event_deck=reshuffled, event_discard=())
    event_id = state.event_deck[0]
    return replace(
        state, event_deck=state.event_deck[1:], event_discard=(*state.event_discard, event_id)
    ), event_id


def _give(state: GameState, player_id: str, cards: list[Card]) -> GameState:
    p = _get(state, player_id)
    return _put(state, replace(p, hand=(*p.hand, *cards)))


def _change_faith(scenario: Scenario, state: GameState, player_id: str, delta: int) -> GameState:
    """Clamp faith to [0, max]; reaching 0 turns the god mortal. Mortals are unaffected."""
    p = _get(state, player_id)
    if p.mortal or delta == 0:
        return state
    faith = max(0, min(scenario.settings.max_faith, p.faith + delta))
    state = _put(state, replace(p, faith=faith))
    return _fall(state, player_id) if faith == 0 else state


def _fall(state: GameState, player_id: str) -> GameState:
    """A god turns mortal: their hand becomes public loot and leadership moves on."""
    p = _get(state, player_id)
    state = _put(state, replace(p, hand=(), plan=None))
    state = replace(state, loot=(*state.loot, *p.hand))
    state = _log(state, f"{p.name} lost all faith and turned mortal. Their stuff is up for grabs.")
    if state.leader_id == player_id:
        seats = state.players
        i = seats.index(_get(state, player_id))
        heir = next((s for s in (*seats[i + 1 :], *seats[:i]) if not s.mortal), None)
        if heir is not None:
            state = _log(replace(state, leader_id=heir.id), f"{heir.name} is now the leader.")
    return state


def _check_over(state: GameState) -> GameState:
    if state.status is Status.IN_PROGRESS and all(p.mortal for p in state.players):
        state = replace(state, status=Status.LOST, phase=Phase.GAME_OVER)
        state = _log(state, "Every god has turned mortal. The pantheon is no more.")
    return state


def _needed(scenario: Scenario, project: Project) -> Counter[str]:
    """Remaining requirement counts per resource tag."""
    need = Counter({r.tag: r.count for r in scenario.project(project.def_id).requires})
    for pledge in project.pledges:
        tag = scenario.card(pledge.card.def_id).provides
        if tag is not None:
            need[tag] -= 1
    return +need  # drops non-positive entries


def _abandon(scenario: Scenario, state: GameState) -> GameState:
    project = state.project
    assert project is not None
    for pledge in project.pledges:
        state = _give(state, pledge.player_id, [pledge.card])
    name = scenario.project(project.def_id).name
    return _log(replace(state, project=None), f"The {name} was abandoned; pledges were returned.")


# --- Setup ---------------------------------------------------------------------------------


def new_game(scenario: Scenario, players: list[tuple[str, str]], seed: int) -> GameState:
    """Shuffle decks, deal perks, and resolve the first night."""
    if not players:
        raise ValueError("a game needs at least one player")
    if len(players) > MAX_PLAYERS:
        raise ValueError(f"at most {MAX_PLAYERS} players")
    if len({pid for pid, _ in players}) != len(players):
        raise ValueError("duplicate player ids")
    rng = GameRNG(seed)
    cards = [d.id for d in scenario.cards for _ in range(d.copies)]
    deck = tuple(rng.shuffled([Card(uid, def_id) for uid, def_id in enumerate(cards)]))
    events = tuple(rng.shuffled([e.id for e in scenario.events for _ in range(e.copies)]))
    perks = rng.shuffled([p.id for p in scenario.perks])
    faith = scenario.settings.start_faith
    state = GameState(
        seed=seed,
        rng_state=rng.state,
        scenario_id=scenario.id,
        players=tuple(
            Player(pid, name, faith, perks[i % len(perks)] if perks else None)
            for i, (pid, name) in enumerate(players)
        ),
        leader_id=players[0][0],
        deck=deck,
        event_deck=events,
    )
    state = _night(scenario, state, rng)
    return replace(state, rng_state=rng.state)


# --- Night ---------------------------------------------------------------------------------


def _night(scenario: Scenario, state: GameState, rng: GameRNG) -> GameState:
    """Blessings from built projects, then a random event. Ends in the day phase."""
    state = _log(state, f"Night {state.day} falls.")
    for project_id in state.completed_projects:
        project = scenario.project(project_id)
        if project.nightly_faith:
            state = _log(state, f"The {project.name} restores {project.nightly_faith} faith.")
            for p in state.players:
                state = _change_faith(scenario, state, p.id, project.nightly_faith)
    state, event_id = _draw_event(state, rng)
    if event_id is not None:
        state = _apply_event(scenario, state, scenario.event(event_id), rng)
    players = tuple(replace(p, plan=None) for p in state.players)
    return _check_over(replace(state, players=players, phase=Phase.DAY, last_event=event_id))


def _apply_event(scenario: Scenario, state: GameState, event: EventDef, rng: GameRNG) -> GameState:
    state = _log(state, f"Event: {event.name}. {event.text}".strip())
    if event.prevented_by is not None and event.prevented_by in state.completed_projects:
        name = scenario.project(event.prevented_by).name
        return _log(state, f"The {name} kept everyone safe.")
    for pid in [p.id for p in state.players]:
        if _get(state, pid).mortal:
            continue
        delta = event.faith
        perk = _perk(scenario, _get(state, pid))
        if delta < 0 and perk is not None:
            delta = min(0, delta + perk.event_shield)
        state = _change_faith(scenario, state, pid, delta)
        if _get(state, pid).mortal:
            continue
        found: list[Card] = []
        for _ in range(event.draw):
            state, card = _draw(state, rng)
            if card is not None:
                found.append(card)
        if found:
            state = _give(state, pid, found)
            state = _log(state, f"{_get(state, pid).name} found {_describe_all(scenario, found)}.")
        for _ in range(event.lose_cards):
            p = _get(state, pid)
            if not p.hand:
                break
            lost = p.hand[rng.randrange(len(p.hand))]
            state = _put(state, replace(p, hand=_without(p.hand, lost.uid)))
            state = replace(state, discard=(*state.discard, lost))
            state = _log(state, f"{p.name} lost {describe(scenario, lost)}.")
    return state


# --- Day -----------------------------------------------------------------------------------


def _resolve_day(scenario: Scenario, state: GameState, rng: GameRNG) -> GameState:
    """All plans are in: pay faith, then gather, in seat order. Ends in the evening phase."""
    state = _log(state, "Everyone has locked in. The gods go gathering.")
    for pid in [p.id for p in state.players]:
        p = _get(state, pid)
        if p.mortal or p.plan is None:
            continue
        amount = p.plan
        if amount == 0:
            state = _log(state, f"{p.name} stayed home.")
            continue
        state = _log(state, f"{p.name} sacrificed {amount} faith.")
        state = _change_faith(scenario, state, pid, -amount)  # paid before gathering
        if _get(state, pid).mortal:
            continue
        perk = _perk(scenario, p)
        found: list[Card] = []
        for _ in range(amount + (perk.extra_draw if perk else 0)):
            state, card = _draw(state, rng)
            if card is None:
                break
            found.append(card)
        state = _give(state, pid, found)
        state = _log(state, f"{p.name} found {_describe_all(scenario, found)}.")
    players = tuple(replace(p, plan=None) for p in state.players)
    return _check_over(replace(state, players=players, phase=Phase.EVENING))


# --- Legality ------------------------------------------------------------------------------


def legal_actions(scenario: Scenario, state: GameState, player_id: str) -> list[Action]:
    me = state.player(player_id)
    if me is None or me.mortal or state.phase is Phase.GAME_OVER:
        return []
    leader = state.leader_id == me.id
    others = [p.id for p in state.players if p.id != me.id and not p.mortal]
    actions: list[Action] = []
    if state.phase is Phase.DAY:
        if me.plan is None:
            actions.extend(Sacrifice(n) for n in range(me.faith + 1))
    else:
        needed = _needed(scenario, state.project) if state.project else Counter[str]()
        for card in me.hand:
            d = scenario.card(card.def_id)
            if d.kind is CardKind.CONSUMABLE:
                actions.append(Consume(card.uid))
            if d.provides is not None and needed[d.provides] > 0:
                actions.append(Pledge(card.uid))
            actions.extend(GiveCard(card.uid, t) for t in others)
        actions.extend(TakeLoot(c.uid) for c in state.loot)
        if state.project:
            actions.extend(
                Unpledge(pl.card.uid) for pl in state.project.pledges if pl.player_id == me.id
            )
        relics = sum(scenario.card(c.def_id).kind is CardKind.RELIC for c in me.hand)
        if relics >= scenario.settings.relics_per_apotheosis:
            actions.extend(Apotheosis(p.id) for p in state.players if p.mortal)
        if leader:
            if state.project:
                actions.append(AbandonProject())
            else:
                actions.extend(
                    StartProject(p.id)
                    for p in scenario.projects
                    if p.id not in state.completed_projects
                )
            actions.append(EndEvening())
    if leader:
        actions.extend(SetLeader(t) for t in others)
    return actions


def validate(scenario: Scenario, state: GameState, player_id: str, action: Action) -> None:
    if state.phase is Phase.GAME_OVER:
        raise InvalidAction("game is over")
    me = state.player(player_id)
    if me is None:
        raise InvalidAction("unknown player")
    if me.mortal:
        raise InvalidAction("mortals cannot act")
    if action not in legal_actions(scenario, state, player_id):
        raise InvalidAction(f"illegal action: {action}")


# --- Transitions ---------------------------------------------------------------------------


def apply_action(
    scenario: Scenario, state: GameState, player_id: str, action: Action, rng: GameRNG
) -> GameState:
    me = _get(state, player_id)
    match action:
        case Sacrifice(amount=amount):
            state = _log(_put(state, replace(me, plan=amount)), f"{me.name} locked in.")
            if not state.awaiting_plan:
                state = _resolve_day(scenario, state, rng)
        case GiveCard(card=uid, target=target):
            card = _find(me.hand, uid)
            state = _give(_put(state, replace(me, hand=_without(me.hand, uid))), target, [card])
            receiver = _get(state, target).name
            state = _log(state, f"{me.name} gave {describe(scenario, card)} to {receiver}.")
        case Consume(card=uid):
            card = _find(me.hand, uid)
            perk = _perk(scenario, me)
            gain = scenario.card(card.def_id).faith + (perk.consume_bonus if perk else 0)
            state = _put(state, replace(me, hand=_without(me.hand, uid)))
            state = replace(state, discard=(*state.discard, card))
            state = _change_faith(scenario, state, me.id, gain)
            name = scenario.card(card.def_id).name
            state = _log(state, f"{me.name} consumed {name} (+{gain} faith).")
        case TakeLoot(card=uid):
            card = _find(state.loot, uid)
            state = _give(replace(state, loot=_without(state.loot, uid)), me.id, [card])
            state = _log(state, f"{me.name} took {scenario.card(card.def_id).name} from the loot.")
        case StartProject(project=project_id):
            state = replace(state, project=Project(project_id))
            name = scenario.project(project_id).name
            state = _log(state, f"{me.name} started building the {name}.")
        case Pledge(card=uid):
            assert state.project is not None
            card = _find(me.hand, uid)
            pledges = (*state.project.pledges, PledgeEntry(me.id, card))
            project = replace(state.project, pledges=pledges)
            state = replace(_put(state, replace(me, hand=_without(me.hand, uid))), project=project)
            name = scenario.project(project.def_id).name
            card_name = scenario.card(card.def_id).name
            state = _log(state, f"{me.name} pledged {card_name} to the {name}.")
            if not _needed(scenario, project):
                state = replace(
                    state,
                    project=None,
                    completed_projects=(*state.completed_projects, project.def_id),
                    discard=(*state.discard, *(pl.card for pl in project.pledges)),
                )
                state = _log(state, f"The {name} is complete!")
        case Unpledge(card=uid):
            assert state.project is not None
            pledges = state.project.pledges
            card = next(pl.card for pl in pledges if pl.card.uid == uid)
            kept = tuple(pl for pl in pledges if pl.card.uid != uid)
            project = replace(state.project, pledges=kept)
            state = _give(replace(state, project=project), me.id, [card])
            state = _log(state, f"{me.name} took back {scenario.card(card.def_id).name}.")
        case AbandonProject():
            state = _abandon(scenario, state)
        case Apotheosis(target=target):
            n = scenario.settings.relics_per_apotheosis
            relics = [c for c in me.hand if scenario.card(c.def_id).kind is CardKind.RELIC][:n]
            spent = {c.uid for c in relics}
            state = _put(state, replace(me, hand=tuple(c for c in me.hand if c.uid not in spent)))
            state = replace(state, discard=(*state.discard, *relics))
            other = _get(state, target)
            faith = min(scenario.settings.restored_faith, scenario.settings.max_faith)
            state = _put(state, replace(other, faith=faith))
            state = _log(state, f"{me.name} spent {n} relics: {other.name} is divine again!")
        case SetLeader(target=target):
            state = replace(state, leader_id=target)
            state = _log(state, f"{me.name} made {_get(state, target).name} the leader.")
        case EndEvening():
            if state.project is not None:
                state = _abandon(scenario, state)
            state = replace(state, discard=(*state.discard, *state.loot), loot=())
            state = _log(state, f"{me.name} ended the evening.")
            if state.day >= scenario.settings.days:
                state = replace(state, status=Status.WON, phase=Phase.GAME_OVER)
                state = _log(state, "The exile is over: the gods return to the Pantheon!")
            else:
                state = _night(scenario, replace(state, day=state.day + 1), rng)
        case _:
            raise InvalidAction(f"unknown action: {action}")
    return _check_over(state)


def step(scenario: Scenario, state: GameState, player_id: str, action: Action) -> GameState:
    """Pure transition: validate, then apply (resolving day/night as needed)."""
    validate(scenario, state, player_id, action)
    rng = GameRNG(state.seed, state.rng_state)
    new = apply_action(scenario, state, player_id, action, rng)
    return replace(new, rng_state=rng.state)
