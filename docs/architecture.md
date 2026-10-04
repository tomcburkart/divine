# Architecture

```
Engine (pure Python)  ←  Server (FastAPI/WebSocket)  ←  Browser client
        ↑                         
  CLI / simulation / AI agents
```

## Engine (`ravine_like.engine`)
No networking, HTTP, UI or database imports. Transition model: `GameState + Action + RNG → GameState`
(`rules.step`). `GameState` and `Player` are frozen dataclasses, so a failed action can never
mutate state. `Game` is a thin facade: `legal_actions(pid)`, `step(pid, action)`, `observe(pid)`,
`Game.replay(...)`.

- **Actions**: explicit dataclasses (`Gather`, `Fortify`, `Share`, `Rest`). Placeholders.
- **Rules** (`rules.py`): `validate` → `apply_action` → `check_game_over` → `end_of_round`.
- **RNG**: `GameRNG`, seeded; its state is stored in `GameState.rng_state`, so a game is fully
  reproducible from `seed + action list` and a serialized state resumes exactly.
- **Serialization**: `state_to_dict/state_from_dict`, `action_to_dict/action_from_dict` (JSON-safe).
- **Observations**: `Observation(player_id, state)`; currently the full state, but frontends and
  agents must use it so hidden information can be added later.

## Agents
`PlayerAgent.act(observation, legal_actions) -> Action`; `RandomAgent` is included and
`ravine_like.simulate.play_game` runs agents with no server.

## Server (`ravine_like.server`)
Server-authoritative. `rooms.py` holds in-memory `GameRoom`s (no persistence); `protocol.py`
defines versioned JSON messages (`join_game`, `ready`, `player_action`, `leave_game` →
`player_joined`, `player_left`, `game_started`, `game_state`, `error`); `app.py` only
translates messages to engine calls and broadcasts per-player views. No rules live here.
Players have no authentication; a random player id lets a browser rejoin its seat.

## Frontend (`web/`)
Framework-free TypeScript; renders state and the server-supplied legal actions.

## Future local-host mode
Because the engine is a library and the server is a thin adapter, the same code can run on a host
device (e.g. packaged on a laptop/phone) with a QR code pointing to its LAN address. Not
implemented yet.
