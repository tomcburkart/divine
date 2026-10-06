import pytest

from divine.agents import ScriptedAgent, parse_strategy
from divine.engine import Game, Pledge, Sacrifice, StartProject, Status
from divine.scenarios import PLACEHOLDER as S
from divine.scenarios import SCENARIOS
from divine.simulate import benchmark, play_game, team_agents

ROSTER = [f"p{i}" for i in range(4)]


def play(team: list[str], seed: int = 1, scenario=S) -> Game:
    game = Game([(pid, pid.upper()) for pid in ROSTER], scenario, seed=seed)
    return play_game(game, team_agents(scenario, team, ROSTER, seed))


def actions_of(game: Game, kind: type) -> list[tuple[str, object]]:
    return [(pid, a) for pid, a in game.history if isinstance(a, kind)]


@pytest.mark.parametrize(
    "team", [["idle"], ["hoarder"], ["investor"], ["steward"], ["hoarder", "investor"]]
)
@pytest.mark.parametrize("scenario_id", sorted(SCENARIOS))
def test_scripted_teams_finish_their_games(team, scenario_id):
    for seed in range(5):
        game = play(team, seed, SCENARIOS[scenario_id])
        assert game.state.status in (Status.WON, Status.LOST)


def test_strategies_are_deterministic():
    assert play(["hoarder", "investor"]).history == play(["hoarder", "investor"]).history


def test_idle_never_gathers_and_hoarders_never_build():
    idle = play(["idle"])
    assert all(a == Sacrifice(0) for _, a in actions_of(idle, Sacrifice))
    mixed = play(["hoarder", "investor"])
    hoarders = {"p0", "p2"}
    assert not [pid for pid, _ in actions_of(mixed, Pledge) if pid in hoarders]


def test_investors_build_projects():
    game = play(["investor"])
    assert actions_of(game, StartProject) and actions_of(game, Pledge)
    assert any(line.endswith(" is complete!") for line in game.state.log)


def test_strategy_specs():
    assert parse_strategy("investor:2").reserve == 2
    assert parse_strategy("idle").reserve is None
    with pytest.raises(ValueError):
        parse_strategy("gambler")


def test_agents_only_choose_legal_actions():
    game = Game([(pid, pid) for pid in ROSTER], S, seed=3)
    team = {pid: parse_strategy("investor") for pid in ROSTER}
    agent = ScriptedAgent(S, team["p0"], team)
    for _ in range(200):
        if game.is_over:
            break
        for pid in ROSTER:
            legal = game.legal_actions(pid)
            action = agent.act(game.observe(pid), legal)
            if action is not None:
                assert action in legal
                game.step(pid, action)
                break
        else:
            leader = game.state.leader_id
            game.step(leader, next(a for a in game.legal_actions(leader) if a.kind != "EndGame"
                                   and a.kind != "SetLeader"))


def test_benchmark_is_reproducible():
    a = benchmark(S, ["hoarder", "investor"], 3, 6, seed=5, workers=1)
    assert a == benchmark(S, ["hoarder", "investor"], 3, 6, seed=5, workers=1)
    assert a.games == 6 and 0 <= a.won <= 1


def test_strategy_options_and_no_food_ping_pong():
    s = parse_strategy("investor:efficient=1:feed_gluttons=1")
    assert (s.efficient, s.feed_gluttons, s.reserve) == (True, True, 1)
    with pytest.raises(ValueError):
        parse_strategy("investor:bogus=1")
    for seed in range(5):
        assert play(["steward", "investor"], seed).state.status is not Status.IN_PROGRESS
