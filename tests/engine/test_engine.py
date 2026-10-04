import pytest

from ravine_like.agents import RandomAgent
from ravine_like.engine import (
    Fortify,
    Game,
    Gather,
    InvalidAction,
    Rest,
    Share,
    Status,
    action_from_dict,
    action_to_dict,
    state_from_dict,
    state_to_dict,
)
from ravine_like.simulate import play_game

ROSTER = [("a", "Ann"), ("b", "Bo")]


def test_turn_order_and_illegal_actions_do_not_mutate():
    g = Game(ROSTER, seed=1)
    before = g.state
    with pytest.raises(InvalidAction):
        g.step("b", Gather())
    with pytest.raises(InvalidAction):
        g.step("a", Share("a"))
    assert g.state is before
    assert g.legal_actions("b") == []


def test_round_transition():
    g = Game(ROSTER, seed=1)
    g.step("a", Rest())
    assert g.state.current_player_id == "b"
    g.step("b", Rest())
    assert g.state.round == 2 and g.state.current_player_id == "a"
    assert len(g.state.active_events) == 1


def test_fortify_and_win():
    g = Game([("a", "Ann")], seed=1)
    g.state = g.state.__class__(**{**g.state.__dict__, "beacon": 3})
    g.step("a", Fortify())
    assert g.state.status is Status.WON
    with pytest.raises(InvalidAction):
        g.step("a", Rest())


def test_loss_by_round_limit():
    g = Game([("a", "Ann")], seed=1)
    while not g.is_over:
        g.step("a", Rest())
    assert g.state.status is Status.LOST
    assert g.state.round > g.state.max_rounds or not g.state.players[0].alive


def test_determinism_serialization_and_replay():
    def run() -> Game:
        g = Game(ROSTER, seed=7)
        agents = {"a": RandomAgent(1), "b": RandomAgent(2)}
        return play_game(g, agents)

    g1, g2 = run(), run()
    assert g1.state == g2.state
    assert state_from_dict(state_to_dict(g1.state)) == g1.state
    replayed = Game.replay(ROSTER, 7, g1.history)
    assert replayed.state == g1.state


def test_action_roundtrip_and_bad_action():
    a = Share("b")
    assert action_from_dict(action_to_dict(a)) == a
    with pytest.raises(ValueError):
        action_from_dict({"type": "Nope"})


def test_observation_and_invariants():
    g = Game(ROSTER, seed=3)
    assert g.observe("a").state == g.state
    play_game(g, {"a": RandomAgent(1), "b": RandomAgent(2)})
    for p in g.state.players:
        assert p.supplies >= 0 and 0 <= p.health <= 3
