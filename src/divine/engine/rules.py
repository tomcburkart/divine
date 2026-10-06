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
    Begin,
    ChooseCharacter,
    Consume,
    EndEvening,
    EndGame,
    EndNight,
    GiveCard,
    Pledge,
    Sacrifice,
    SetLeader,
    StartProject,
    TakeLoot,
    Unpledge,
)
from .entities import Card, Gathering, Player, Project
from .entities import Pledge as PledgeEntry
from .rng import GameRNG
from .scenario import ANY_CATEGORY, CardKind, EventDef, PerkDef, Scenario, Target
from .state import MAX_DIFFICULTY, MAX_PLAYERS, MIN_DIFFICULTY, GameState, Phase, Status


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
    """The god's perk, or None once its limited uses are spent."""
    perk = scenario.perk(player.perk)
    if perk is not None and perk.uses is not None and player.perk_used >= perk.uses:
        return None
    return perk


def _use_perk(scenario: Scenario, state: GameState, player_id: str) -> GameState:
    """Count one use of the god's perk; a limited perk says when it is used up."""
    p = _get(state, player_id)
    perk = scenario.perk(p.perk)
    if perk is None or perk.uses is None:
        return state
    state = _put(state, replace(p, perk_used=p.perk_used + 1))
    if p.perk_used + 1 >= perk.uses:
        state = _log(state, f"{p.name} has used up the powers of the {perk.name}.")
    return state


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


def _shuffle_events(
    scenario: Scenario, event_ids: list[str], difficulty: float, players: int, rng: GameRNG
) -> tuple[str, ...]:
    """Shuffle the event deck; the difficulty brings harmful events nearer the top."""
    weight = scenario.settings.harm_weight(difficulty, players)
    weights = [weight if scenario.event(e).harmful else 1.0 for e in event_ids]
    return tuple(rng.weighted_shuffled(event_ids, weights))


def _draw_event(
    scenario: Scenario, state: GameState, rng: GameRNG
) -> tuple[GameState, str | None]:
    if not state.event_deck:
        if not state.event_discard:
            return state, None
        reshuffled = _shuffle_events(
            scenario, list(state.event_discard), state.difficulty, len(state.players), rng
        )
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


def _needed(scenario: Scenario, state: GameState, project: Project) -> Counter[str]:
    """Remaining requirement counts per resource tag."""
    cost = scenario.cost(project.def_id, len(state.players), state.difficulty)
    need = Counter({r.tag: r.count for r in cost})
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


def new_game(
    scenario: Scenario,
    players: list[tuple[str, str]],
    seed: int,
    difficulty: float | None = None,
) -> GameState:
    """Shuffle the decks and lay out the face-down character cards (perks) to choose from.

    ``difficulty`` (0-10, default from the scenario settings) makes harmful night events
    come up more often; see ``Settings.harm_weight``.

    There is at least one character card per player; with more players than perks, perks
    repeat. A scenario without perks skips choosing and goes straight to the first night.
    """
    if not players:
        raise ValueError("a game needs at least one player")
    if len(players) > MAX_PLAYERS:
        raise ValueError(f"at most {MAX_PLAYERS} players")
    if len({pid for pid, _ in players}) != len(players):
        raise ValueError("duplicate player ids")
    difficulty = scenario.settings.difficulty if difficulty is None else float(difficulty)
    if not MIN_DIFFICULTY <= difficulty <= MAX_DIFFICULTY:
        raise ValueError(f"difficulty must be between {MIN_DIFFICULTY} and {MAX_DIFFICULTY}")
    rng = GameRNG(seed)
    cards = [d.id for d in scenario.cards for _ in range(d.copies)]
    deck = tuple(rng.shuffled([Card(uid, def_id) for uid, def_id in enumerate(cards)]))
    event_ids = [e.id for e in scenario.events for _ in range(e.copies)]
    events = _shuffle_events(scenario, event_ids, difficulty, len(players), rng)
    # The first night is never harmful: nobody should lose before playing a single day.
    gentle = next((i for i, e in enumerate(events) if not scenario.event(e).harmful), 0)
    events = (events[gentle], *events[:gentle], *events[gentle + 1 :])
    perks = [p.id for p in scenario.perks]
    slots = max(len(perks), len(players)) if perks else 0
    characters = tuple(rng.shuffled([perks[i % len(perks)] for i in range(slots)]))
    faith = scenario.settings.start_faith
    state = GameState(
        seed=seed,
        rng_state=rng.state,
        scenario_id=scenario.id,
        players=tuple(Player(pid, name, faith) for pid, name in players),
        leader_id=players[0][0],
        characters=characters,
        difficulty=difficulty,
        deck=deck,
        event_deck=events,
        phase=Phase.CHOOSE,
    )
    if not characters:
        state = _night(scenario, state, rng)
    return replace(state, rng_state=rng.state)


# --- Night ---------------------------------------------------------------------------------


def _report(state: GameState, line: str) -> GameState:
    """A line for tonight's report (shown on the night screen) and the log."""
    return _log(replace(state, night_report=(*state.night_report, line)), line)


def _night(scenario: Scenario, state: GameState, rng: GameRNG) -> GameState:
    """Blessings from built projects, then a random event. Waits in NIGHT for the leader."""
    state = _log(replace(state, gatherings=(), night_report=()), f"Night {state.day} falls.")
    for project_id in state.completed_projects:
        project = scenario.project(project_id)
        if project.nightly_faith:
            state = _report(state, f"The {project.name} restores {project.nightly_faith} faith.")
            for p in state.players:
                state = _change_faith(scenario, state, p.id, project.nightly_faith)
    state, event_id = _draw_event(scenario, state, rng)
    if event_id is not None:
        state = _apply_event(scenario, state, scenario.event(event_id), rng)
    players = tuple(replace(p, plan=None) for p in state.players)
    return _check_over(replace(state, players=players, phase=Phase.NIGHT, last_event=event_id))


def _shelter(
    scenario: Scenario, state: GameState, event: EventDef, targets: list[str]
) -> tuple[GameState, set[str]]:
    """Built projects guarding the event's category shelter its targets from the harm, the
    weakest first (earliest seat on ties). Reusable projects go first; a single-use one is
    used up once it has sheltered anyone. Several projects add up."""
    if not event.harmful:
        return state, set()
    guards = sorted(
        (
            pid
            for pid in state.completed_projects
            if {event.category, ANY_CATEGORY} & set(scenario.project(pid).protects)
        ),
        key=lambda pid: scenario.project(pid).single_use,
    )
    waiting = sorted((_get(state, pid) for pid in targets), key=lambda p: p.faith)
    alive = sum(not p.mortal for p in state.players)
    covered: set[str] = set()
    for guard in guards:
        if not waiting:
            break
        project = scenario.project(guard)
        room = len(waiting) if project.shelters is None else project.shelters
        inside, waiting = waiting[:room], waiting[room:]
        covered |= {p.id for p in inside}
        who = "everyone" if len(inside) == alive > 1 else ", ".join(p.name for p in inside)
        if project.single_use:
            built = tuple(p for p in state.completed_projects if p != guard)
            state = replace(state, completed_projects=built)
            state = _report(state, f"The {project.name} protected {who}, and was used up.")
        else:
            state = _report(state, f"The {project.name} protected {who}.")
    return state, covered


def _targets(state: GameState, event: EventDef, rng: GameRNG) -> list[str]:
    alive = [p for p in state.players if not p.mortal]
    if not alive:
        return []
    match event.target:
        case Target.RANDOM:
            return [alive[rng.randrange(len(alive))].id]
        case Target.WEAKEST:
            return [min(alive, key=lambda p: p.faith).id]
        case _:
            return [p.id for p in alive]


def _apply_event(scenario: Scenario, state: GameState, event: EventDef, rng: GameRNG) -> GameState:
    state = _log(state, f"Event: {event.name}.")
    targets = _targets(state, event, rng)
    state, covered = _shelter(scenario, state, event, targets)
    for pid in targets:
        before = _get(state, pid)
        protected = pid in covered
        delta = event.faith
        perk = _perk(scenario, before)
        shield = 0
        if delta < 0 and protected:
            delta = 0
        elif delta < 0 and perk is not None:
            shield = min(perk.event_shield, -delta)
            delta += shield
        state = _change_faith(scenario, state, pid, delta)
        if shield:
            state = _use_perk(scenario, state, pid)
        after = _get(state, pid)
        if after.faith < before.faith:
            state = _report(state, f"{after.name} lost {before.faith - after.faith} faith.")
        elif after.faith > before.faith:
            state = _report(state, f"{after.name} regained {after.faith - before.faith} faith.")
        elif event.faith < 0 and not protected:
            state = _report(state, f"{after.name} shrugged it off.")
        if after.mortal:
            state = _report(state, f"{after.name} turned mortal!")
            continue
        found: list[Card] = []
        for _ in range(event.draw):
            state, card = _draw(state, rng)
            if card is not None:
                found.append(card)
        if found:
            state = _give(state, pid, found)
            state = _report(state, f"{after.name} found {_describe_all(scenario, found)}.")
        for _ in range(0 if protected else event.lose_cards):
            p = _get(state, pid)
            if not p.hand:
                break
            lost = p.hand[rng.randrange(len(p.hand))]
            state = _put(state, replace(p, hand=_without(p.hand, lost.uid)))
            state = replace(state, discard=(*state.discard, lost))
            state = _report(state, f"{p.name} lost {describe(scenario, lost)}.")
    return state


# --- Day -----------------------------------------------------------------------------------


def _resolve_day(scenario: Scenario, state: GameState, rng: GameRNG) -> GameState:
    """All plans are in: pay faith, then gather, in seat order. Ends in the evening phase."""
    state = _log(state, "Everyone has locked in. The gods go gathering.")
    boosts = [pid for pid in state.completed_projects if scenario.project(pid).gather_bonus]
    bonus = sum(scenario.project(pid).gather_bonus for pid in boosts)
    results: list[Gathering] = []
    for pid in [p.id for p in state.players]:
        p = _get(state, pid)
        if p.mortal or p.plan is None:
            continue
        amount = p.plan
        if amount == 0:
            state = _log(state, f"{p.name} stayed home.")
            results.append(Gathering(pid, 0))
            continue
        state = _log(state, f"{p.name} sacrificed {amount} faith.")
        state = _change_faith(scenario, state, pid, -amount)  # paid before gathering
        if _get(state, pid).mortal:
            results.append(Gathering(pid, amount, fell=True))
            continue
        perk = _perk(scenario, p)
        extra = perk.draw_bonus(amount) if perk else 0
        found: list[Card] = []
        for _ in range(amount + extra + bonus):
            state, card = _draw(state, rng)
            if card is None:
                break
            found.append(card)
        state = _give(state, pid, found)
        if extra:
            state = _use_perk(scenario, state, pid)
        state = _log(state, f"{p.name} found {_describe_all(scenario, found)}.")
        results.append(Gathering(pid, amount, tuple(found)))
    used = [pid for pid in boosts if scenario.project(pid).single_use]
    if used and any(r.found for r in results):
        built = tuple(p for p in state.completed_projects if p not in used)
        state = replace(state, completed_projects=built)
        for pid in used:
            state = _log(state, f"The {scenario.project(pid).name} has done its job and is gone.")
    players = tuple(replace(p, plan=None) for p in state.players)
    state = replace(state, players=players, phase=Phase.EVENING, gatherings=tuple(results))
    return _check_over(state)


# --- Legality ------------------------------------------------------------------------------


def legal_actions(scenario: Scenario, state: GameState, player_id: str) -> list[Action]:
    me = state.player(player_id)
    if me is None or me.mortal or state.phase is Phase.GAME_OVER:
        return []
    leader = state.leader_id == me.id
    others = [p.id for p in state.players if p.id != me.id and not p.mortal]
    actions: list[Action] = []
    if state.phase is Phase.CHOOSE:
        if me.character is None:
            actions.extend(ChooseCharacter(slot) for slot in state.free_characters())
        if leader and not state.awaiting_character:
            actions.append(Begin())
    elif state.phase is Phase.NIGHT:
        if leader:
            actions.append(EndNight())
    elif state.phase is Phase.DAY:
        if me.plan is None:
            actions.extend(Sacrifice(n) for n in range(me.faith + 1))
    else:
        needed = _needed(scenario, state, state.project) if state.project else Counter[str]()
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
        actions.append(EndGame())
    return actions


def validate(scenario: Scenario, state: GameState, player_id: str, action: Action) -> None:
    if state.phase is Phase.GAME_OVER:
        raise InvalidAction("game is over")
    me = state.player(player_id)
    if me is None:
        raise InvalidAction("unknown player")
    if me.mortal:
        raise InvalidAction("mortals cannot act")
    if isinstance(action, ChooseCharacter) and me.character is None:
        if action.slot not in state.free_characters():
            raise InvalidAction("Someone was faster with that card. Pick another one!")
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
            bonus = perk.consume_bonus if perk else 0
            gain = scenario.card(card.def_id).faith + bonus
            state = _put(state, replace(me, hand=_without(me.hand, uid)))
            state = replace(state, discard=(*state.discard, card))
            state = _change_faith(scenario, state, me.id, gain)
            name = scenario.card(card.def_id).name
            state = _log(state, f"{me.name} consumed {name} (+{gain} faith).")
            if bonus:
                state = _use_perk(scenario, state, me.id)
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
            if not _needed(scenario, state, project):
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
        case ChooseCharacter(slot=slot):
            perk_id = state.characters[slot]
            state = _put(state, replace(me, character=slot, perk=perk_id))
            perk = scenario.perk(perk_id)
            state = _log(state, f"{me.name} is the {perk.name if perk else perk_id}!")
        case Begin():
            state = _night(scenario, state, rng)
        case EndNight():
            state = replace(state, phase=Phase.DAY)
            state = _log(state, f"{me.name} ended the night. Dawn breaks.")
        case EndGame():
            state = replace(state, status=Status.ENDED, phase=Phase.GAME_OVER)
            state = _log(state, f"{me.name} ended the game.")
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
