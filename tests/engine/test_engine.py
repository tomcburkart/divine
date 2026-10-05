import json
from dataclasses import replace
from typing import Any

import pytest

from divine.agents import RandomAgent
from divine.engine import (
    AbandonProject,
    Apotheosis,
    Consume,
    EndEvening,
    Game,
    GiveCard,
    InvalidAction,
    Phase,
    Pledge,
    Sacrifice,
    SetLeader,
    StartProject,
    Status,
    TakeLoot,
    Unpledge,
    action_from_dict,
    action_to_dict,
    state_from_dict,
    state_to_dict,
)
from divine.engine.entities import Card
from divine.scenarios import PLACEHOLDER as S
from divine.simulate import play_game

ROSTER = [("a", "Ann"), ("b", "Bo")]
TOTAL_CARDS = sum(c.copies for c in S.cards)


def make(roster: list[tuple[str, str]] = ROSTER, **changes: Any) -> Game:
    """A game whose players start with 3 faith, no perk and an empty hand (unless overridden)."""
    g = Game(roster, S, seed=1)
    players = tuple(replace(p, faith=3, perk=None, hand=()) for p in g.state.players)
    g.state = replace(g.state, players=players, log=(), **changes)
    return g


def set_player(g: Game, pid: str, **changes: Any) -> None:
    players = tuple(replace(p, **changes) if p.id == pid else p for p in g.state.players)
    g.state = replace(g.state, players=players)


def cards(*def_ids: str, start: int = 100) -> tuple[Card, ...]:
    return tuple(Card(start + i, d) for i, d in enumerate(def_ids))


def hand(g: Game, pid: str) -> tuple[Card, ...]:
    p = g.state.player(pid)
    assert p is not None
    return p.hand


def faith(g: Game, pid: str) -> int:
    p = g.state.player(pid)
    assert p is not None
    return p.faith


def all_cards(g: Game) -> list[Card]:
    s = g.state
    pledged = [pl.card for pl in s.project.pledges] if s.project else []
    return [*s.deck, *s.discard, *s.loot, *pledged, *(c for p in s.players for c in p.hand)]


def test_new_game_setup():
    g = Game(ROSTER, S, seed=1)
    s = g.state
    assert (s.day, s.phase, s.leader_id) == (1, Phase.DAY, "a")
    assert s.last_event is not None  # the first night has already happened
    assert all(p.perk is not None for p in s.players)
    assert len(all_cards(g)) == TOTAL_CARDS
    with pytest.raises(ValueError):
        Game([(str(i), str(i)) for i in range(9)], S)


def test_day_plans_are_hidden_irreversible_and_resolve_together():
    g = make(deck=cards("res_a", "res_b", "junk"))
    g.step("a", Sacrifice(2))
    assert g.state.phase is Phase.DAY and hand(g, "a") == ()  # nothing resolves yet
    before = g.state
    with pytest.raises(InvalidAction):
        g.step("a", Sacrifice(1))
    assert g.state is before
    a_seen_by_b = g.observe("b").view["players"][0]
    assert a_seen_by_b["locked_in"] and a_seen_by_b["plan"] is None
    assert g.observe("a").view["players"][0]["plan"] == 2

    g.step("b", Sacrifice(0))
    assert g.state.phase is Phase.EVENING
    assert faith(g, "a") == 1 and [c.def_id for c in hand(g, "a")] == ["res_a", "res_b"]
    assert faith(g, "b") == 3 and hand(g, "b") == ()


def test_extra_draw_perk():
    g = make(deck=cards("res_a", "res_b", "junk"))
    set_player(g, "a", perk="extra_draw")
    g.step("a", Sacrifice(1))
    g.step("b", Sacrifice(0))
    assert len(hand(g, "a")) == 2


def test_sacrificing_all_faith_turns_mortal_before_gathering():
    g = make(deck=cards("res_a", "res_b"))
    set_player(g, "a", faith=2, hand=cards("relic", start=200))
    g.step("a", Sacrifice(2))
    g.step("b", Sacrifice(0))
    a = g.state.player("a")
    assert a is not None and a.mortal and a.hand == ()
    assert len(g.state.deck) == 2  # gathered nothing
    assert [c.def_id for c in g.state.loot] == ["relic"]
    assert g.state.leader_id == "b"
    assert g.legal_actions("a") == []
    g.step("b", TakeLoot(200))
    assert [c.def_id for c in hand(g, "b")] == ["relic"]


def test_everyone_mortal_loses():
    g = make([("a", "Ann")])
    g.step("a", Sacrifice(3))
    assert g.state.status is Status.LOST and g.state.phase is Phase.GAME_OVER


def test_evening_give_and_consume_capped():
    g = make(phase=Phase.EVENING)
    set_player(g, "a", faith=5, hand=cards("food_3", "res_a"))
    g.step("a", Consume(100))
    assert faith(g, "a") == S.settings.max_faith
    assert g.state.discard[-1].uid == 100
    g.step("a", GiveCard(101, "b"))
    assert hand(g, "a") == () and hand(g, "b") == (Card(101, "res_a"),)


def test_project_completes_and_consumes_pledges():
    g = make(phase=Phase.EVENING)
    set_player(g, "a", hand=cards("res_a", "res_a", "res_a"))
    set_player(g, "b", hand=cards("res_b", "res_b", "junk", start=200))
    g.step("a", StartProject("shelter"))
    assert Pledge(202) not in g.legal_actions("b")  # junk provides nothing
    for uid in (100, 101, 102):
        g.step("a", Pledge(uid))
    assert Pledge(203) not in g.legal_actions("a")  # A is fully pledged
    g.step("b", Pledge(200))
    g.step("b", Pledge(201))
    assert g.state.project is None and g.state.completed_projects == ("shelter",)
    assert {c.uid for c in g.state.discard} >= {100, 101, 102, 200, 201}
    assert StartProject("shelter") not in g.legal_actions("a")


def test_unpledge_abandon_and_end_evening_return_pledges():
    g = make(phase=Phase.EVENING, loot=cards("res_c", start=300), event_deck=("calm",))
    set_player(g, "a", hand=cards("res_a", "res_a"))
    g.step("a", StartProject("shelter"))
    g.step("a", Pledge(100))
    g.step("a", Unpledge(100))
    assert len(hand(g, "a")) == 2
    g.step("a", Pledge(100))
    g.step("a", AbandonProject())
    assert len(hand(g, "a")) == 2 and g.state.project is None
    g.step("a", StartProject("shelter"))
    g.step("a", Pledge(101))
    g.step("a", EndEvening())
    assert len(hand(g, "a")) == 2 and g.state.project is None
    assert g.state.loot == () and Card(300, "res_c") in g.state.discard
    assert (g.state.day, g.state.phase) == (2, Phase.DAY)


def test_leader_only_actions_and_handover():
    g = make(phase=Phase.EVENING)
    for action in (StartProject("shelter"), EndEvening(), SetLeader("a")):
        with pytest.raises(InvalidAction):
            g.step("b", action)
    g.step("a", SetLeader("b"))
    assert EndEvening() in g.legal_actions("b") and EndEvening() not in g.legal_actions("a")


def test_apotheosis_restores_a_mortal():
    g = make(phase=Phase.EVENING)
    set_player(g, "a", hand=cards("relic", "relic", "relic", "res_a"))
    set_player(g, "b", faith=0)
    g.step("a", Apotheosis("b"))
    assert faith(g, "b") == S.settings.restored_faith
    assert [c.def_id for c in hand(g, "a")] == ["res_a"]
    assert sum(c.def_id == "relic" for c in g.state.discard) == 3


@pytest.mark.parametrize(
    ("built", "perk", "expected"),
    [((), None, 2), (("shelter",), None, 3), ((), "shield", 3), (("shrine",), None, 3)],
)
def test_night_storm(built, perk, expected):
    g = make(phase=Phase.EVENING, event_deck=("storm",), completed_projects=built)
    set_player(g, "a", perk=perk)
    g.step("a", EndEvening())
    assert g.state.last_event == "storm" and faith(g, "a") == expected


def test_win_after_last_day():
    g = make(phase=Phase.EVENING, day=S.settings.days)
    g.step("a", EndEvening())
    assert g.state.status is Status.WON


def test_empty_deck_reshuffles_discard():
    g = make(deck=(), discard=cards("res_a", "res_b"))
    g.step("a", Sacrifice(2))
    g.step("b", Sacrifice(0))
    assert sorted(c.def_id for c in hand(g, "a")) == ["res_a", "res_b"]
    assert g.state.discard == ()


def test_view_hides_private_information():
    g = make(phase=Phase.EVENING)
    set_player(g, "b", hand=cards("relic", "res_a"))
    view = g.observe("a").view
    hidden, public = view["players"][1]["hand"]
    assert hidden == {"hidden": True, "kind": "relic"}
    assert public["name"] == "Resource A"
    assert g.observe("b").view["players"][1]["hand"][0]["name"] == "Relic"
    text = json.dumps(view)
    for secret in ("seed", "rng_state", '"deck"', "event_deck", "Relic"):
        assert secret not in text


def test_determinism_serialization_and_replay():
    def run() -> Game:
        g = Game(ROSTER, S, seed=7)
        return play_game(g, {"a": RandomAgent(1), "b": RandomAgent(2)}, max_steps=500)

    g1, g2 = run(), run()
    assert g1.state == g2.state
    assert state_from_dict(json.loads(json.dumps(state_to_dict(g1.state)))) == g1.state
    assert Game.replay(ROSTER, S, 7, g1.history).state == g1.state


def test_invariants_under_random_play():
    for seed in range(20):
        roster = [(f"p{i}", f"P{i}") for i in range(4)]
        g = Game(roster, S, seed=seed)
        play_game(g, {pid: RandomAgent(seed * 10 + i) for i, (pid, _) in enumerate(roster)}, 800)
        uids = [c.uid for c in all_cards(g)]
        assert len(uids) == TOTAL_CARDS == len(set(uids))
        assert all(0 <= p.faith <= S.settings.max_faith for p in g.state.players)
        assert all(p.hand == () for p in g.state.players if p.mortal)


def test_action_roundtrip_and_bad_action():
    for a in (Sacrifice(2), GiveCard(3, "b"), EndEvening()):
        assert action_from_dict(action_to_dict(a)) == a
    with pytest.raises(ValueError):
        action_from_dict({"type": "Nope"})
    with pytest.raises(ValueError):
        action_from_dict({"type": "Sacrifice", "bogus": 1})
