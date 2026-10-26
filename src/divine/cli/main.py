"""Development CLI. Uses the same engine as the server."""

from __future__ import annotations

import argparse
import os
import socket
from pathlib import Path
from typing import Any

from ..engine import Game, InvalidAction, Scenario, action_to_dict
from ..scenarios import resolve
from ..simulate import benchmark


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return str(s.getsockname()[0])
    except OSError:
        return "127.0.0.1"


def _public_url(host: str, port: int) -> str | None:
    """The address other devices should open, if this machine can tell. Inside a container
    it only sees the container's own address, so it needs DIVINE_PUBLIC_URL."""
    if url := os.environ.get("DIVINE_PUBLIC_URL"):
        return url.rstrip("/")
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        return None
    return f"http://{_lan_ip() if host == '0.0.0.0' else host}:{port}"


def cmd_simulate(
    scenario: Scenario,
    games: int,
    players: list[int],
    teams: list[str],
    seed: int,
    difficulty: float | None,
) -> None:
    """One row per team, one column per player count: share of games won and more."""
    level = scenario.settings.difficulty if difficulty is None else difficulty
    print(
        f"{scenario.name}, difficulty {level:g}: {games} games per cell "
        "(won, gods mortal at the end, built)"
    )
    width = max(len(t) for t in teams)
    print(" " * width + "".join(f" | {n} players".ljust(34) for n in players))
    for team in teams:
        cells = [
            benchmark(scenario, team.split(","), n, games, seed, difficulty=difficulty)
            for n in players
        ]
        print(team.ljust(width) + "".join(f" | {c}".ljust(34) for c in cells))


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

    url = _public_url(host, port)
    print(f"Theme: {scenario.name} ({scenario.id})")
    if url:
        print(f"Open on this machine or on phones on the same network: {url}")
    else:
        print(
            f"Running in a container. Open http://localhost:{port} on this computer, and "
            f"http://<this computer's network address>:{port} on phones. Set DIVINE_PUBLIC_URL "
            "to show that address in the lobby."
        )
    uvicorn.run(create_app(RoomManager(scenario), public_url=url), host=host, port=port)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="divine")
    parser.add_argument(
        "--scenario", default="exile", help="bundled theme id or path to a scenario .toml file"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("play")
    p.add_argument("--players", type=int, default=2)
    p.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("simulate", help="benchmark teams of scripted strategies")
    s.add_argument("--games", type=int, default=1000)
    s.add_argument("--players", default="2,4,6", help="comma-separated player counts")
    s.add_argument(
        "--team",
        action="append",
        help="comma-separated strategies seated in turn (random, idle, hoarder, investor; "
        "e.g. investor:2 for a reserve of 2); repeat for more teams",
    )
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--difficulty", type=float, help="0-10; default: the scenario's")
    v = sub.add_parser("server")
    v.add_argument("--host", default="0.0.0.0")
    v.add_argument("--port", type=int, default=8000)
    v.add_argument("--scenario", default=argparse.SUPPRESS, help="same as the global option")
    a = parser.parse_args(argv)
    scenario = resolve(a.scenario)
    if a.cmd == "play":
        cmd_play(scenario, a.players, a.seed)
    elif a.cmd == "simulate":
        teams = a.team or ["random", "idle", "hoarder", "investor", "steward"]
        players = [int(n) for n in a.players.split(",")]
        cmd_simulate(scenario, a.games, players, teams, a.seed, a.difficulty)
    else:
        cmd_server(scenario, a.host, a.port)


if __name__ == "__main__":
    main()
