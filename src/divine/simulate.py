"""Run agents against the engine without any server, and benchmark teams of strategies."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .agents import PlayerAgent, RandomAgent, ScriptedAgent, parse_strategy
from .engine import Begin, EndEvening, EndNight, Game, Scenario, Status

ADVANCE = (Begin, EndNight, EndEvening)


def play_game(game: Game, agents: Mapping[str, PlayerAgent], max_steps: int = 10_000) -> Game:
    """Let everyone who can act take turns round-robin until the game ends or times out.

    An agent may pass (return None) until the state next changes. Once everyone has passed,
    the leader moves the game on (starts the first night, ends the night or the evening),
    just as a leader at the table waits for everyone to be done.
    """
    seats = [p.id for p in game.state.players]
    passed: set[str] = set()
    turn = 0
    for _ in range(max_steps):
        if game.is_over:
            break
        actors = [pid for pid in seats if pid not in passed and game.legal_actions(pid)]
        if not actors:
            leader = game.state.leader_id
            advance = next(
                (a for a in game.legal_actions(leader) if isinstance(a, ADVANCE)), None
            )
            if advance is None:
                break
            game.step(leader, advance)
            passed.clear()
            continue
        pid = actors[turn % len(actors)]
        turn += 1
        action = agents[pid].act(game.observe(pid), game.legal_actions(pid))
        if action is None:
            passed.add(pid)
        else:
            game.step(pid, action)
            passed.clear()
    return game


# --- Benchmark -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    status: Status
    day: int  # the day the game ended on
    mortals: int  # gods mortal at the end
    faith: int  # total faith at the end
    built: int  # projects completed


def team_agents(
    scenario: Scenario, team: Sequence[str], roster: Sequence[str], seed: int
) -> dict[str, PlayerAgent]:
    """Seat strategies from ``team`` in order, cycling if there are more seats."""
    strategies = {pid: parse_strategy(team[i % len(team)]) for i, pid in enumerate(roster)}
    agents: dict[str, PlayerAgent] = {}
    for i, (pid, strategy) in enumerate(strategies.items()):
        if strategy.scripted:
            agents[pid] = ScriptedAgent(scenario, strategy, strategies)
        else:
            agents[pid] = RandomAgent(seed * 100 + i)
    return agents


def play_one(
    scenario: Scenario,
    team: Sequence[str],
    players: int,
    seed: int,
    difficulty: float | None = None,
) -> Outcome:
    roster = [f"p{n}" for n in range(players)]
    game = Game([(pid, pid.upper()) for pid in roster], scenario, seed, difficulty)
    play_game(game, team_agents(scenario, team, roster, seed))
    s = game.state
    return Outcome(
        status=s.status,
        day=s.day,
        mortals=sum(p.mortal for p in s.players),
        faith=sum(p.faith for p in s.players),
        built=sum(line.endswith(" is complete!") for line in s.log),
    )


def _batch(args: tuple[Scenario, tuple[str, ...], int, range, float | None]) -> list[Outcome]:
    scenario, team, players, seeds, difficulty = args
    return [play_one(scenario, team, players, seed, difficulty) for seed in seeds]


@dataclass(frozen=True)
class Summary:
    games: int
    won: float  # share of games won
    mortals: float  # average gods mortal at the end
    faith: float  # average faith per god at the end
    built: float  # average projects completed
    lost_on: float  # average day of defeat (0 if never lost)
    timeouts: float = 0.0  # share of games that hit the step limit (an agent looping)

    def __str__(self) -> str:
        text = f"{self.won:4.0%} won, {self.mortals:.1f} mortal, {self.built:.1f} built"
        return text + (f", {self.timeouts:.0%} TIMED OUT" if self.timeouts else "")


def summarize(outcomes: Sequence[Outcome], players: int) -> Summary:
    n = len(outcomes)
    lost = [o.day for o in outcomes if o.status is Status.LOST]
    return Summary(
        games=n,
        won=sum(o.status is Status.WON for o in outcomes) / n,
        mortals=sum(o.mortals for o in outcomes) / n,
        faith=sum(o.faith for o in outcomes) / n / players,
        built=sum(o.built for o in outcomes) / n,
        lost_on=sum(lost) / len(lost) if lost else 0.0,
        timeouts=sum(o.status is Status.IN_PROGRESS for o in outcomes) / n,
    )


def benchmark(
    scenario: Scenario,
    team: Sequence[str],
    players: int,
    games: int,
    seed: int = 0,
    workers: int | None = None,
    difficulty: float | None = None,
) -> Summary:
    """Play ``games`` games (seeds ``seed`` onwards), in parallel processes."""
    chunks = max(1, min(games, (workers or 8) * 4))
    seeds = [range(seed + i, seed + games, chunks) for i in range(chunks)]
    jobs = [(scenario, tuple(team), players, s, difficulty) for s in seeds]
    if workers == 1:
        outcomes = [o for job in jobs for o in _batch(job)]
    else:
        # Imported here: the browser host (Pyodide) imports this module but has no processes.
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as pool:
            outcomes = [o for batch in pool.map(_batch, jobs) for o in batch]
    return summarize(outcomes, players)
