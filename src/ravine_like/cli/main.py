"""Development CLI. Uses the same engine as the server."""

from __future__ import annotations

import argparse
import socket
from collections import Counter

from ..agents import RandomAgent
from ..engine import Game, InvalidAction, action_to_dict
from ..simulate import play_game


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return str(s.getsockname()[0])
    except OSError:
        return "127.0.0.1"


def cmd_simulate(games: int, players: int, seed: int) -> None:
    results: Counter[str] = Counter()
    for i in range(games):
        roster = [(f"p{n}", f"P{n}") for n in range(players)]
        game = Game(roster, seed=seed + i)
        agents = {pid: RandomAgent(seed + i * 100 + n) for n, (pid, _) in enumerate(roster)}
        results[str(play_game(game, agents).state.status)] += 1
    print(dict(results))


def cmd_play(players: int, seed: int) -> None:
    game = Game([(f"p{n}", f"P{n + 1}") for n in range(players)], seed=seed)
    while not game.is_over:
        s = game.state
        pid = s.current_player_id
        assert pid is not None
        me = s.player(pid)
        assert me is not None
        print(
            f"\nRound {s.round} beacon {s.beacon}/{s.beacon_goal} | {me.name}: "
            f"supplies={me.supplies} health={me.health}"
        )
        legal = game.legal_actions(pid)
        for i, a in enumerate(legal):
            print(f"  [{i}] {action_to_dict(a)}")
        try:
            game.step(pid, legal[int(input("> "))])
        except (ValueError, IndexError, InvalidAction):
            print("invalid choice")
    print(f"\nGame over: {game.state.status}")


def cmd_server(host: str, port: int) -> None:
    import uvicorn

    ip = _lan_ip() if host == "0.0.0.0" else host
    print(f"Open on this machine or on phones on the same network: http://{ip}:{port}")
    uvicorn.run("ravine_like.server.app:app", host=host, port=port)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ravine-like")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("play")
    p.add_argument("--players", type=int, default=2)
    p.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("simulate")
    s.add_argument("--games", type=int, default=1000)
    s.add_argument("--players", type=int, default=2)
    s.add_argument("--seed", type=int, default=0)
    v = sub.add_parser("server")
    v.add_argument("--host", default="0.0.0.0")
    v.add_argument("--port", type=int, default=8000)
    a = parser.parse_args(argv)
    if a.cmd == "play":
        cmd_play(a.players, a.seed)
    elif a.cmd == "simulate":
        cmd_simulate(a.games, a.players, a.seed)
    else:
        cmd_server(a.host, a.port)


if __name__ == "__main__":
    main()
