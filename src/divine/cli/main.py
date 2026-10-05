"""Development CLI. Uses the same engine as the server."""

from __future__ import annotations

import argparse
import socket
from collections import Counter
from typing import Any

from ..agents import RandomAgent
from ..engine import Game, InvalidAction, Scenario, action_to_dict
from ..scenarios import resolve
from ..simulate import play_game


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return str(s.getsockname()[0])
    except OSError:
        return "127.0.0.1"


def cmd_simulate(scenario: Scenario, games: int, players: int, seed: int) -> None:
    results: Counter[str] = Counter()
    for i in range(games):
        roster = [(f"p{n}", f"P{n}") for n in range(players)]
        game = Game(roster, scenario, seed=seed + i)
        agents = {pid: RandomAgent(seed + i * 100 + n) for n, (pid, _) in enumerate(roster)}
        results[str(play_game(game, agents).state.status)] += 1
    print(dict(results))


def _card(c: dict[str, Any]) -> str:
    return f"?{c['kind']}" if c.get("hidden") else str(c["name"])


def cmd_play(scenario: Scenario, players: int, seed: int) -> None:
    """Hot-seat: pick who acts, then what they do."""
    game = Game([(f"p{n}", f"P{n + 1}") for n in range(players)], scenario, seed=seed)
    seen = 0
    while not game.is_over:
        log = game.state.log
        print("\n".join(log[seen:]))
        seen = len(log)
        actors = [p for p in game.state.players if game.legal_actions(p.id)]
        v = game.observe(actors[0].id).view
        print(f"\n== Day {v['day']}/{v['days']} {v['phase']} | leader {v['leader_id']}")
        for p in v["players"]:
            hand = ", ".join(_card(c) for c in p["hand"]) or "-"
            print(f"  {p['name']} ({p['id']}): faith {p['faith']} | {hand}")
        try:
            if len(actors) > 1:
                names = " ".join(f"[{i}] {p.name}" for i, p in enumerate(actors))
                me = actors[int(input(f"Who acts? {names} > "))]
            else:
                me = actors[0]
            legal = game.legal_actions(me.id)
            for i, a in enumerate(legal):
                print(f"  [{i}] {action_to_dict(a)}")
            game.step(me.id, legal[int(input(f"{me.name} > "))])
        except (ValueError, IndexError, InvalidAction):
            print("invalid choice")
    print("\n".join(game.state.log[seen:]))
    print(f"\nGame over: {game.state.status}")


def cmd_server(scenario: Scenario, host: str, port: int) -> None:
    import uvicorn

    from ..server.app import create_app
    from ..server.rooms import RoomManager

    ip = _lan_ip() if host == "0.0.0.0" else host
    print(f"Theme: {scenario.name} ({scenario.id})")
    print(f"Open on this machine or on phones on the same network: http://{ip}:{port}")
    uvicorn.run(create_app(RoomManager(scenario)), host=host, port=port)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="divine")
    parser.add_argument(
        "--scenario", default="exile", help="bundled theme id or path to a scenario .toml file"
    )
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
    v.add_argument("--scenario", default=argparse.SUPPRESS, help="same as the global option")
    a = parser.parse_args(argv)
    scenario = resolve(a.scenario)
    if a.cmd == "play":
        cmd_play(scenario, a.players, a.seed)
    elif a.cmd == "simulate":
        cmd_simulate(scenario, a.games, a.players, a.seed)
    else:
        cmd_server(scenario, a.host, a.port)


if __name__ == "__main__":
    main()
