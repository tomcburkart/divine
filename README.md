# Divine

A cooperative survival game for groups playing together in person, each on their own phone over
the local network. Gods exiled from the Pantheon must survive on earth with only one perk each.
The tone is comical, and the setting is a generic mythology drawing on Greek myth, with
swappable scenarios planned. It is a non-commercial fan project inspired by cooperative
stranded-survival board games, with its own setting, names and content.

The core product is a pure-Python **game engine**; the web server, browser UI, CLI and AI
agents are adapters around it.

## Install

```bash
uv sync
```

## Test / lint

```bash
uv run pytest
uv run ruff check . && uv run mypy
```

## Run

```bash
uv run divine server            # local multiplayer server on 0.0.0.0:8000
uv run divine simulate --games 1000   # balance benchmark of scripted teams
uv run divine play              # terminal hot-seat
```

### Play from phones on the same network

1. Run `uv run divine server`; it prints a URL like `http://192.168.1.20:8000`.
2. Open it on each device (same Wi-Fi), enter a name; one player taps **Create game**.
3. Others enter the 4-character room code and tap **Join**. Everyone taps **Ready**.

No database, accounts or cloud are needed; rooms live in memory.

## Status

Milestone 2: the full night → day → evening cycle is playable end to end on phones, with
the default "The Exile" theme (`src/divine/scenarios/exile.toml`); run another theme with
`uv run divine --scenario path/to/theme.toml server`. See `docs/game-design.md` and
`docs/architecture.md`. The web client source is in `web/` (compiled output is committed).
