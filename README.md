# divine (`ravine-like`)

An **original** cooperative survival game project. It is inspired only by the general design
space of cooperative survival games (exploration, resource management, stochastic events,
round-based play). It uses its own rules, terminology and assets and reproduces nothing
from any existing game.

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
uv run ravine-like server            # local multiplayer server on 0.0.0.0:8000
uv run ravine-like simulate --games 1000
uv run ravine-like play              # terminal hot-seat
```

### Play from phones on the same network

1. Run `uv run ravine-like server`; it prints a URL like `http://192.168.1.20:8000`.
2. Open it on each device (same Wi-Fi), enter a name; one player taps **Create game**.
3. Others enter the 4-character room code and tap **Join**. Everyone taps **Ready**.

No database, accounts or cloud are needed; rooms live in memory.

## Status

Milestone 1: skeletal vertical slice (engine → FastAPI/WebSocket → minimal browser client).
Mechanics are placeholders. See `docs/architecture.md` and `docs/game-design.md`.
The web client source is in `web/` (compiled output is committed).
