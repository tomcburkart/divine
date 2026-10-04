# CLAUDE.md

Online multiplayer version of a cooperative survival board game. Python package `ravine_like`
(repo dir `divine`). Milestone 1 vertical slice: engine → FastAPI/WebSocket → minimal browser
client. **All mechanics are placeholders** (`Gather`/`Fortify`/`Share`/`Rest`, a "beacon" win
track); expect them to be replaced wholesale.

## Commands

```bash
uv sync                                   # install (Python >= 3.12, uv-managed)
uv run pytest                             # all tests
uv run pytest tests/engine -k replay      # single test
uv run ruff check . && uv run mypy        # lint + strict type check (mypy covers src/ only)
uv run ravine-like server                 # LAN server on 0.0.0.0:8000, prints phone URL
uv run ravine-like play --players 2       # terminal hot-seat
uv run ravine-like simulate --games 1000 --players 2   # RandomAgent win/loss counts
cd web && npm install && npm run build    # recompile web/src/main.ts -> web/static/main.js
```

Run pytest, ruff and mypy before considering a change done. After rule changes, run
`simulate` as a sanity check on balance.

## Architecture (dependency direction is strict)

```
engine/  ← server/ (FastAPI)  ← web/ (TS browser client)
   ↑
cli/, simulate.py, agents/
```

- **`engine/` is pure Python.** No networking, HTTP, UI, DB or global `random` imports. All game
  rules live here and only here.
- **Transition model**: `rules.step(state, player_id, action) -> new_state`, which runs
  `validate → apply_action → check_game_over → end_of_round (when everyone has acted) →
  check_game_over`. `Game` (`engine/game.py`) is a thin facade over this: `legal_actions`,
  `step`, `observe`, `replay`, `from_state`.
- **Immutability**: `GameState`, `Player` and all `Action`s are frozen dataclasses. Update via
  `dataclasses.replace` (see `rules._update`). An invalid action raises `InvalidAction` and the
  state object is left untouched — tests assert identity (`g.state is before`).
- **Determinism**: randomness only through `GameRNG`; its state is stored in
  `GameState.rng_state` and rebuilt each `step`. A game must be exactly reproducible from
  `seed + action history`, and a serialized state must resume identically. Never call
  `random` directly in the engine; never iterate over sets/unordered data when it affects
  outcomes.
- **Turn order** is derived, not stored: `GameState.current_player_id` = first living player in
  seat order with `acted == False`. `end_of_round` resets `acted`.
- **Observations**: frontends and agents must read state via `Game.observe(pid)`, not
  `game.state`, so hidden information can be added later. Today it returns the full state.
- **Agents** implement `PlayerAgent.act(observation, legal_actions) -> Action`
  (`agents/__init__.py`); `simulate.play_game` runs them with no server.

### Server (`server/`)

- `app.py` only translates WebSocket JSON to `GameRoom` calls and broadcasts per-player views.
  **No rules in the server.**
- `rooms.py`: in-memory `RoomManager`/`GameRoom` (lost on restart, never garbage-collected).
  4-hex-char room codes. No auth: the server issues a random player id, the browser keeps it in
  `sessionStorage` and sends it on reconnect to reclaim its seat.
- `protocol.py`: versioned messages (`"v": 1`). Client→server: `join_game`, `ready`,
  `player_action`, `leave_game`. Server→client: `player_joined`, `player_left`,
  `game_started`, `game_state` (`{state, legal_actions}`), `error`.
- The client renders whatever `legal_actions` the server sends; it never decides legality.

### Web client (`web/`)

- Framework-free TypeScript, no bundler. **`web/static/main.js` is committed build output** so
  the server runs without Node — after editing `web/src/main.ts`, run `npm run build` and commit
  both files.
- `app.py` locates `web/` via `Path(__file__).parents[3]`, so the server only finds the client
  when run from a source checkout (fine with `uv run`, breaks if installed as a wheel).

## Adding or changing a mechanic — checklist

1. New action: frozen dataclass in `engine/actions.py`, add it to `ACTION_TYPES`, export from
   `engine/__init__.py`.
2. Legality in `rules.legal_actions` (`validate` relies on it); effect in `rules.apply_action`.
3. New state fields: add to `GameState`/`Player`; if they are tuples/enums/nested dataclasses,
   update `state_to_dict`/`state_from_dict` in `engine/serialization.py` so the round-trip test
   still passes.
4. Random effects draw from the passed-in `rng`, never a fresh one.
5. Update `web/src/main.ts` if it needs to display the new state, rebuild.
6. Add engine tests (`tests/engine/`); the determinism/replay test must keep passing.

## Conventions

- Ruff (line length 100, rules E,F,I,UP,B) and `mypy --strict` on `src/`.
- Python 3.12 syntax is used (PEP 695 generics, `match`, `StrEnum`).
- `docs/architecture.md` and `docs/game-design.md` describe intent; keep them in sync when the
  design changes.
- The docs currently commit to original names, rules and assets (no third-party game text, art
  or terminology). Respect that unless the owner decides otherwise.
