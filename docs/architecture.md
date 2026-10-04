# Architecture

```
Engine (pure Python)  ←  Server (FastAPI/WebSocket)  ←  Browser client
        ↑                         
  CLI / simulation / AI agents
```

## Engine (`divine.engine`)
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
`divine.simulate.play_game` runs agents with no server.

## Server (`divine.server`)
Server-authoritative. `rooms.py` holds in-memory `GameRoom`s (no persistence); `protocol.py`
defines versioned JSON messages (`join_game`, `ready`, `player_action`, `leave_game` →
`player_joined`, `player_left`, `game_started`, `game_state`, `error`); `app.py` only
translates messages to engine calls and broadcasts per-player views. No rules live here.
Players have no authentication; a random player id lets a browser rejoin its seat
(seat selection on rejoin is planned, see below).

## Frontend (`web/`)
Framework-free TypeScript; renders state and the server-supplied legal actions.

## Planned changes (from `game-design.md`)

None of this is implemented yet.

- **Phases.** Replace the sequential-turn loop with `NIGHT → DAY → EVENING` per day.
  The three phases use different interaction models:
  - `NIGHT` resolves automatically, with no player input: draw an event and apply its effect.
  - `DAY` uses commit-then-reveal. Each active god submits a `Sacrifice(n)` plan, which is
    stored in the state but hidden from the others; they only see a "locked in" flag. When the
    last plan arrives, all plans resolve in one deterministic pass in seat order, drawing cards
    from the shared RNG/deck, so that replay stays exact. Plans can't be changed once
    submitted. The server submits `Sacrifice(0)` for a seat that is empty when the
    day starts or that disconnects before locking in, and records it in the history like any
    other action.
  - `EVENING` is free-form. Any non-mortal player may act at any time, in any order:
    `GiveCard`, `Consume(card, target)`, `Pledge`/`Unpledge`, `Apotheosis`. Leader-only
    actions are `StartProject`, `AbandonProject` (returns pledged cards to their owners),
    `EndEvening` and `SetLeader`.
    A project's completion is checked after every pledge, and the pledged cards are consumed
    at that point. `EndEvening` abandons an open project first, so no pledges survive
    into the night. `TakeLoot` moves a card from the loot pile to a hand. The server already processes messages one at a time, so there are no races.
  - The idea of "whose turn is it" goes away. `legal_actions(pid)` depends on the phase and the
    player (and on whether they are the leader). The `(player_id, action)` history still fully
    determines the game.
- **Hidden information.** Cards carry a `visibility` (public/private) and a `type`.
  `Game.observe(pid)` returns a redacted view: other players' private cards appear as
  `{type, hidden}` only, their pending day plans as a flag only, and the deck order, `seed`
  and `rng_state` are always stripped. **Today `state_to_dict` sends `seed` and `rng_state`
  to every client.** A client could use them to simulate draws and events before choosing,
  and could read hidden cards from the raw JSON. The server must send each player their own
  observation, never the raw state.
- **Decks.** The resource and event decks are finite shuffled tuples in `GameState`, shuffled
  with `GameRNG`, each with a discard pile that is reshuffled into a new deck when the deck
  runs out. They are never sent to clients. `GameState` also holds a public `loot` pile
  (a mortal god's former hand) and at most one open project with its pledges.
- **Leader.** `GameState.leader_id` belongs to the engine, because it gates legal actions.
  Initially it is the first seat. If the leader disconnects, the server picks a random
  connected player and applies it as a `SetLeader` action, so the change is recorded in the
  history and replay stays exact.
- **Faith and mortality.** Faith is both health and the gathering currency. A god at 0 faith
  stays in the seat list with a `mortal` status and has no legal actions until restored. Their
  hand moves to `loot` at that moment by an apotheosis, which costs
  *n* relic cards. The game is lost when every god is mortal and won after the final day.
- **Player count.** A single `MAX_PLAYERS = 8` constant, enforced at room join. Beyond that,
  rules never assume a player count. Balance numbers that should scale (event damage,
  project costs) are functions of the player count.
- **Seats vs connections.** The game keeps a fixed list of seats from the start. A seat whose
  connection drops becomes free. Anyone joining a started game sees the free seats and picks
  one; we rely on players' good intent and use no auth. The `sessionStorage` player id stays
  as a convenience for automatic reclaim.
- **Scenarios as data.** Cards, events, names and flavour text live in a scenario package or
  data files, separate from the mechanics, so a new mythology can be added by swapping content.
  The engine refers to cards and events by id and by mechanical effect, never by flavour.
  Event effects that depend on game state need a small, typed effect vocabulary in the engine
  rather than arbitrary code in scenario files.

## Hosting

LAN-only by design: it is an in-person social game. No accounts, database or cloud. A possible
later addition is a QR code on the host screen that points to its LAN address.
