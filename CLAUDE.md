# CLAUDE.md

*Divine*: a light-hearted cooperative survival game played in person on phones over LAN.
Gods exiled from the Pantheon must survive a set number of days on earth. Faith is both their
health and the currency they sacrifice to gather resources; at 0 faith a god turns mortal until
restored with relics. Python package `divine`. Non-commercial fan project.

**Read `docs/game-design.md` before changing mechanics.** It records the owner's decisions:
- choosing characters by flipping face-down cards, then the night → day → evening structure
- a day phase where choices are locked in, then revealed together
- a free-form evening with leader-started projects and consumables that restore faith
- public/private cards
- seat reclaim on reconnect
- any number of players
- swappable scenarios

`docs/architecture.md` ("Planned changes") says how they map onto the engine.

The full day cycle is implemented and playable on phones. **Content lives in TOML theme
files** in `src/divine/scenarios/`: `exile.toml` is the default theme, and
`placeholder.toml` is the mechanics-only set the tests use. Pick one with
`divine --scenario <id or path> server`.

## Commands

```bash
uv sync                                   # install (Python >= 3.12, uv-managed)
uv run pytest                             # all tests
uv run pytest tests/engine -k replay      # single test
uv run ruff check . && uv run mypy        # lint + strict type check (mypy covers src/ only)
uv run divine server                      # LAN server on 0.0.0.0:8000, prints phone URL
uv run divine play --players 2            # terminal hot-seat
uv run divine simulate --games 1000 --players 2,4,6 --team idle --team steward --difficulty 6
                                          # balance benchmark (see docs/balance.md)
cd web && npm install && npm run build    # recompile web/src/main.ts -> src/divine/web/static/main.js
```

Run pytest, ruff and mypy before considering a change done. For UI changes, also run the
server and click through a game on a phone-sized browser window.

## Architecture (dependency direction is strict)

```
engine/  ← server/ (FastAPI)  ← web/ (TS browser client)
   ↑   ↑
   │  scenarios/ (TOML themes + loader.py; imports engine/scenario.py types only)
cli/, simulate.py, agents/
```

`docs/architecture.md` describes each module in detail; the essentials:

- **`engine/` is pure Python.** No networking, HTTP, UI, DB or global `random` imports. All game
  rules live here and only here.
- **Transition model**: `rules.step(scenario, state, player_id, action) -> new_state`
  (`validate → apply_action`; day resolution and night happen inside `apply_action` when
  the last plan arrives / the leader ends the evening). `Game(players, scenario, seed)` is a
  thin facade: `legal_actions`, `step`, `observe`, `replay`, `from_state`.
- **Immutability**: all state types are frozen dataclasses. Update via
  `dataclasses.replace` (see `rules._put`, `rules._give`). An invalid action raises `InvalidAction` and the
  state object is left untouched — tests assert identity (`g.state is before`).
- **Determinism**: randomness only through `GameRNG`; its state is stored in
  `GameState.rng_state` and rebuilt each `step`. A game must be exactly reproducible from
  `seed + action history`, and a serialized state must resume identically. Never call
  `random` directly in the engine; never iterate over sets/unordered data when it affects
  outcomes.
- **No turn order.** Choose (once, at the start): everyone flips a face-down character
  card (`ChooseCharacter`), then the leader acts (`Begin`). Night: the event has already
  resolved; only the leader acts (`EndNight`). Day: every non-mortal god owes one `Sacrifice` (`state.awaiting_plan`).
  Evening: anyone acts in any order; the leader ends it. `legal_actions(pid)` encodes all of
  this, and `validate` just checks membership.
- **Hidden information**: only `Game.observe(pid)` / `views.player_view` may reach clients.
  It hides other players' private cards and plans, and the deck order, seed and RNG state.
  **The shared log goes to everyone, so never name a private card in a log line**: use
  `rules.describe`.
- **Cards are conserved**: they only move between deck, hands, pledges, loot and discard.
- **Agents** implement `PlayerAgent.act(observation, legal_actions) -> Action | None`
  (`agents/__init__.py`; None passes); `simulate.play_game` runs them with no server.
  Deterministic strategies (`idle`, `hoarder`, `investor`, `steward`) live in
  `agents/scripted.py`. After changing content numbers or the difficulty settings, rerun the
  benchmark and update `docs/balance.md`.
- **Difficulty** (0–10, leader picks it in the lobby) only reorders the event deck
  (`GameRNG.weighted_shuffled`, `Settings.harm_weight`); it scales with the player count.

### Server (`server/`)

- `app.py` only translates WebSocket JSON to `GameRoom` calls and broadcasts per-player views.
  **No rules in the server.**
- `rooms.py`: in-memory `RoomManager`/`GameRoom` (lost on restart, never garbage-collected).
  4-hex-char room codes, max 8 seats. No auth: a disconnected seat is free and anyone can take
  it by sending its `player_id`. `GameRoom._maintain()` runs after every change and acts for
  absent players through `Game.step` (so it is in the history): it hands leadership away from
  a free seat and locks in `Sacrifice(0)` for absent gods.
- `protocol.py`: versioned messages (`"v": 3`). Client→server: `join_game`, `ready`,
  `set_difficulty` (first seat, before the start), `player_action`, `leave_game`.
  Server→client: `player_joined` (also any lobby change, with `difficulty`), `player_left`,
  `game_started`, `game_state` (`{view, legal_actions, seats}`), `error`. If you change a
  message shape, bump the version in both `protocol.py` and `web/src/main.ts`.
- The client renders whatever `legal_actions` the server sends; it never decides legality.
- Websocket tests must use the `client` fixture (`with TestClient(app) as client`). Without
  the `with`, every socket runs on its own thread and event loop, and broadcasts to the
  other sockets get lost now and then, so tests hang at random.

### Web client (`web/`)

- Framework-free TypeScript, no bundler. The source is `web/src/main.ts`; the page
  (`index.html`, with all styles) and the build output live inside the package in
  `src/divine/web/`, so an installed wheel serves them too. **`src/divine/web/static/main.js`
  is committed build output** so the server runs without Node — after editing
  `web/src/main.ts`, run `npm run build` and commit both files.

### Distribution

- The wheel must stay self-contained: theme assets and `src/divine/web/` ship inside the
  package (check with `uv build` and serving from an installed copy). The sdist lists its
  files explicitly in `pyproject.toml`, anchored with `/` so nothing in `web/node_modules`
  sneaks in.
- `Dockerfile` installs the package and runs `divine server`; `.github/workflows/docker.yml`
  publishes it to `ghcr.io/tomcburkart/divine`. `.github/workflows/ci.yml` runs the checks.
- A container can't see the host's network address, so `divine server` reads
  `DIVINE_PUBLIC_URL`; `/api/scenario` hands it (or the detected LAN address) to the lobby.
- Licenses: code MIT (`LICENSE`), theme content and art CC BY-NC 4.0 (`LICENSE-CONTENT`).

## Adding or changing a mechanic — checklist

1. New action: frozen dataclass in `engine/actions.py`, add it to `ACTION_TYPES`, export from
   `engine/__init__.py`.
2. Legality in `rules.legal_actions` (`validate` relies on it); effect in `rules.apply_action`.
3. New state fields: add to `GameState`/`Player`/entities, update `state_from_dict` in
   `engine/serialization.py` so the round-trip test still passes, and decide in
   `engine/views.py` what each player may see.
4. New content effect (event/project/perk): add a typed field in `engine/scenario.py`, handle
   it in `rules.py`, describe it in the `*_effect` functions in `views.py` (players see that
   generated text), accept the key in `scenarios/loader.py`, and use it in
   `placeholder.toml` for tests.
5. Random effects draw from the passed-in `rng`, never a fresh one.
6. Update `web/src/main.ts` if it needs to display the new state, then rebuild.
7. Add engine tests (`tests/engine/`). The tests' `make()` helper gives players 3 faith, no
   perk and empty hands. Pin `event_deck` when a test crosses a night.

## Conventions

- Ruff (line length 100, rules E,F,I,UP,B) and `mypy --strict` on `src/`.
- Python 3.12 syntax is used (PEP 695 generics, `match`, `StrEnum`).
- `docs/architecture.md` and `docs/game-design.md` describe intent; keep them in sync when the
  design changes.
- **Content rules.** The project may be published, so never copy names, card text or art from
  the board game that inspired it. The setting is a generic mythology and **must not resemble
  any real religion** (no Abrahamic imagery or terms). Draw flavour from Greek mythology.
- **Tone is comical.** Card and event text should be funny, e.g. "You tripped over a root and
  accidentally cursed. Lose 1 faith."
- Max 8 players for now, via one constant. Don't otherwise hard-code a player count; scale
  balance numbers with it instead.
- **Themes are data.** Names, flavour, stories, icons and images go in the TOML files and
  the theme's asset folder (`scenarios/exile/`), never in Python or TypeScript. Pictures
  are found automatically as `<section>/<id>.webp` (e.g. `perks/god-of-war.webp`), falling
  back to `<section>/generic.webp`. The camp picture, its fire and the ring of gods around it are in
  the theme's `[camp]` section; the client draws each god's animated sprite
  (`sprites/<perk-id>/1.webp`, …, cut with `scripts/cut_sprites.py`) on that ring. To cut a new collage of
  round pictures, use `scripts/crop_collage.py` (see `docs/architecture.md`). Rules text is generated from mechanical fields, so don't write it in
  TOML. Never rename ids in `placeholder.toml`, because the tests use them.
- **Animations** (`web/src/main.ts`) must only play for what changed: add classes based on
  the `Fx` diff, never unconditionally, because every update re-renders the page's HTML.
- LAN-only, in-person play: don't add accounts, databases or cloud hosting.
