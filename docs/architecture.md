# Architecture

```
Engine (pure Python)  ←  Server (FastAPI/WebSocket)  ←  Browser client
   ↑            ↑
scenarios/   CLI / simulation / AI agents
```

## Engine (`divine.engine`)

No networking, HTTP, UI or database imports. Transition model:
`rules.step(scenario, state, player_id, action) -> new_state`. All state (`GameState`,
`Player`, `Card`, `Project`, …) is frozen dataclasses, so a failed action can never mutate
state. `Game` is a thin facade: `legal_actions(pid)`, `step(pid, action)`, `observe(pid)`,
`replay(...)`, `from_state(...)`.

- **Day cycle** (`rules.py`). Night has no phase of its own: it resolves instantly and leaves
  the game in `DAY`.
  - **Night** (`_night`): built projects' nightly blessings, then one event from the event
    deck. It runs at game start and after each `EndEvening`.
  - **Day**: commit-then-reveal. Each non-mortal god submits `Sacrifice(n)` into
    `Player.plan`. Other players see only a "locked in" flag, and a plan can't be changed.
    When the last plan arrives, `_resolve_day` processes the plans in seat order:
    1. Pay the faith. Reaching 0 turns the god mortal, and they draw nothing.
    2. Draw `n` cards, plus any perk bonus.
  - **Evening**: free-form, with no turn order. Any non-mortal god can `GiveCard`, `Consume`
    (own hand, self only), `TakeLoot`, `Pledge`/`Unpledge` or `Apotheosis`. Only the leader
    can `StartProject`, `AbandonProject` (returns pledges) or `EndEvening`. A project
    completes on the pledge that meets its requirements, and that pledge consumes the
    cards. `EndEvening` abandons an open project, discards the loot, then either wins (after
    the last day) or runs the next night.
  - `SetLeader` (leader only) is legal in any phase.
- **Mortality.** `Player.mortal` is `faith == 0`. Turning mortal (`_fall`) moves the god's
  hand to the public `loot` pile. If the god was the leader, leadership passes to the next
  non-mortal seat. Mortals have no legal actions. The game is lost as soon as every god is
  mortal.
- **Cards and decks.** A `Card` is `(uid, def_id)`. Resource and event decks are finite and
  shuffled with `GameRNG` at setup. When a deck is empty, its discard pile is shuffled in as
  a new deck. The engine never deletes cards: they move between deck, hands, pledges, loot
  and discard (tests check this).
- **RNG.** `GameRNG`, seeded, with its state stored in `GameState.rng_state`. A game is
  fully reproducible from `seed + action history`, and a serialized state resumes exactly.
- **Views** (`views.py`). `Game.observe(pid)` returns `Observation(pid, view)`, where `view`
  is a JSON-safe dict and the only game data that may leave the server. It hides:
  - other players' private cards (only `{hidden, kind}` is shown)
  - other players' plans (only `locked_in` is shown)
  - the deck order, `seed` and `rng_state`, which are never included

  The shared `log` is in every view, so log lines must never name a private card
  (`rules.describe` gives only the kind for private cards).
- **Serialization** (`serialization.py`). Full `state_to_dict`/`state_from_dict` for
  saving/resuming. It includes hidden data, so it is never sent to clients.
- **Player count.** `MAX_PLAYERS = 8` (`state.py`), checked by `new_game` and at room join.
  Otherwise the rules never assume a player count.

## Scenarios (`divine.scenarios`)

Content is pure data built from the types in `engine/scenario.py`:
- `CardDef`, `EventDef`, `ProjectDef` and `PerkDef`
- `Settings`: days, start faith, max faith, relics per apotheosis, restored faith

Effects are typed fields, not code:
- events: `faith`, `draw`, `lose_cards`, `prevented_by`
- projects: `nightly_faith`
- perks: `extra_draw`, `event_shield`, `consume_bonus`

New effect kinds need a field here plus handling in `rules.py`. `scenarios/placeholder.py`
is the mechanical placeholder set, and `DEFAULT` points to it. `Game` takes the scenario
explicitly, and the state records its `scenario_id`.

## Agents

`PlayerAgent.act(observation, legal_actions) -> Action`. `RandomAgent` is included, and
`divine.simulate.play_game` runs agents round-robin with no server. (Balance simulation is
not yet adapted to the new rules.)

## Server (`divine.server`)

Server-authoritative. `app.py` only translates messages to `GameRoom` calls and broadcasts
each player their own `state_view`; no rules live there.

- **Protocol** (`protocol.py`): versioned JSON messages, `"v": 2`.
  - Client to server: `join_game {name, player_id?}`, `ready`, `player_action {action}`,
    `leave_game`.
  - Server to client: `player_joined`, `player_left`, `game_started`,
    `game_state {view, legal_actions, seats}`, `error`.
- **Rooms** (`rooms.py`): in memory, with no persistence. Room players are the seats, in
  join order. The first to join is seat 0, and therefore the initial leader.
- **Seats.** After the start no new seats can be added. A disconnected seat is free, and
  `join_game` with a free seat's `player_id` takes it over. There is no auth; we rely on
  players' good intent. The browser remembers its player id in `sessionStorage` for
  automatic rejoin. `GET /api/rooms/{id}` lists seats with their `connected` flag so a
  client can offer free ones.
- **`GameRoom._maintain()`** runs after every change, issuing moves on behalf of absent
  players through `Game.step` (recorded in the history, so replay still works):
  - If the leader's seat is free, a random connected god becomes leader via `SetLeader`.
  - Every disconnected god who still owes a day plan locks in `Sacrifice(0)`. This covers
    both gods absent at dawn and gods who drop out mid-day.

## Frontend (`web/`)

Framework-free TypeScript (`src/main.ts`, compiled to committed `static/main.js`). It renders
the server's view and offers only the server-supplied legal actions, grouped by context:
sacrifice buttons, per-card actions, project, loot, apotheosis and leader controls. It also
shows a seat picker when joining a game already under way.

## Hosting

LAN-only by design: it is an in-person social game. No accounts, database or cloud. A possible
later addition is a QR code on the host screen that points to its LAN address.
