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

- **Choosing** (`Phase.CHOOSE`, once, before night 1). `new_game` shuffles the perk ids
  into `GameState.characters`, one face-down card per slot, with perks repeated if there are
  more players than perks.
  - `ChooseCharacter(slot)` sets `Player.character` and `Player.perk`.
  - A slot that's already taken is rejected with a friendly message. Since the server
    handles messages one at a time, the first tap wins.
  - Views reveal only claimed slots.
  - When everyone has a character, the leader's `Begin` runs the first night.
- **Day cycle** (`rules.py`): `NIGHT → DAY → EVENING`.
  - **Night** (`_night`): built projects' nightly blessings, then one event from the event
    deck, both applied as the game enters `NIGHT`. It runs at game start and after each
    `EndEvening`. The game then waits in `NIGHT` until the leader's `EndNight`.
    - An event affects every god, one random god, or the god with the least faith
      (`EventDef.target`).
    - If a built project protects the event's category (or `"any"`), only the harmful part
      (faith loss, card loss) is cancelled. Reusable protection is used before single-use
      protection, and a single-use project is removed once it has protected.
    - What happened is recorded in `GameState.night_report` for the night screen.
  - **Day**: commit-then-reveal. Each non-mortal god submits `Sacrifice(n)` into
    `Player.plan`. Other players see only a "locked in" flag, and a plan can't be changed.
    When the last plan arrives, `_resolve_day` processes the plans in seat order:
    1. Pay the faith. Reaching 0 turns the god mortal, and they draw nothing.
    2. Draw `n` cards, plus any perk bonus (`PerkDef.draw_bonus`, which may depend on `n`)
       and the sum of built projects' `gather_bonus`. Single-use gathering projects are
       removed after a gathering in which someone found cards.

    The results are stored in `GameState.gatherings` and shown to everyone together during
    the evening. They are cleared at the next night.
  - **Evening**: free-form, with no turn order. Any non-mortal god can `GiveCard`, `Consume`
    (own hand, self only), `TakeLoot`, `Pledge`/`Unpledge` or `Apotheosis`. Only the leader
    can `StartProject`, `AbandonProject` (returns pledges) or `EndEvening`. A project
    completes on the pledge that meets its requirements, and that pledge consumes the
    cards. `EndEvening` abandons an open project, discards the loot, then either wins (after
    the last day) or runs the next night.
  - `SetLeader` and `EndGame` (leader only) are legal in any phase. `EndGame` sets
    `Status.ENDED`.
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
  - private cards inside other players' `gatherings` (only `{hidden, kind}` is shown)
  - the deck order, `seed` and `rng_state`, which are never included

  The shared `log` is in every view, so log lines must never name a private card
  (`rules.describe` gives only the kind for private cards).
- **Serialization** (`serialization.py`). Full `state_to_dict`/`state_from_dict` for
  saving/resuming. It includes hidden data, so it is never sent to clients.
- **Player count.** `MAX_PLAYERS = 8` (`state.py`), checked by `new_game` and at room join.
  Otherwise the rules never assume a player count.

## Scenarios (`divine.scenarios`): themes as data

Each theme is one TOML file in `src/divine/scenarios/`. `loader.py` turns a file into the
engine types from `engine/scenario.py` (`CardDef`, `EventDef`, `ProjectDef`, `PerkDef`,
`CategoryDef`, `Settings`).
- **Sections:** `[scenario]` (id, name, tagline, victory and defeat texts), `[settings]`,
  `[categories]`, `[[resources]]`, `[[relics]]`, `[[consumables]]`, `[[perks]]`,
  `[[projects]]` and `[[events]]`. `exile.toml` is the commented reference.
- **Ids** are derived from names unless given explicitly.
- **Validation:** the loader rejects unknown fields, unknown categories or resources, and
  duplicate ids, with a message naming the item.
- **Choosing a theme:** every `*.toml` in the directory is loaded into `SCENARIOS`.
  `DEFAULT` is `exile` (the Greek-flavoured theme), and `placeholder` is the
  mechanics-only set the tests use. `divine --scenario <id or path> server|play|simulate`
  picks one, and `GET /api/scenario` exposes its name and tagline to the client.

Effects are typed fields, not code:
- **events:** `target` (`all`/`random`/`weakest`), `faith`, `draw`, `lose_cards`, and a
  `category` for protection
- **projects:** `cost`, `protects` (categories or `any`), `single_use`, `gather_bonus`,
  `nightly_faith`
- **perks:** `extra_draw` (optionally limited by `extra_draw_min`/`extra_draw_max` faith
  sacrificed), `event_shield`, `consume_bonus`

The rules text players see ("One random god loses 2 faith.") is generated in `views.py` from
these fields. Scenario files only contain names, flavour, stories and icons, so the text can
never disagree with the rules. A new effect kind needs a field in `engine/scenario.py`,
handling in `rules.py`, a sentence in `views.py`, and a key in the loader.

**Images.** Each theme has an asset folder next to its file with the same name
(`exile.toml` → `exile/`). The server serves the active theme's folder at `/assets/`, and
views send image paths relative to it.
- Resources, relics, consumables, perks and events each use their explicit `image` field,
  or else `<section>/<id>.webp` (also `.png`, `.jpg`), or else `<section>/generic.webp`,
  or else nothing, in which case the UI shows the item's emoji `icon`.
- The loader rejects explicit image paths that don't exist.
- `scripts/crop_collage.py` cuts a collage of round pictures on a plain background into one
  round WebP each, named after the event names:
  `uv run scripts/crop_collage.py <collage.png> src/divine/scenarios/exile/events "Name 1" "Name 2" ...`
  The script declares its own dependencies, Pillow and numpy, so the project doesn't need
  them.

`Game` takes the scenario explicitly, and the state records its `scenario_id`.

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

Framework-free TypeScript (`src/main.ts`, compiled to committed `static/main.js`). Styles are
inline in `index.html`, with colour tokens re-themed per phase via `body[data-phase]`.
Animations are pure CSS keyframes. Each re-render replaces the page's HTML, so on every
server update `diff()` compares the new view with the previous one (`Fx`), and only the
changed things get animation classes:
- a new phase or day slides in, the night card flips in, and character cards flip over
  when claimed
- newly dealt cards
- faith pips that changed
- project progress bars, which grow from their old width
- players who just locked in
- a pop-up when a project is completed

Local re-renders, like opening the menu, use an empty `Fx`, so nothing replays. When you act
on a card, its leaving animation plays for about 280 ms before the action is sent.
`prefers-reduced-motion` turns all animation off. The
client renders the server's view and offers only the server-supplied legal actions:
- **Screen layout:** a sticky top bar (day, phase, your faith, ☰ menu), a strip of god chips
  (tap one for perk and cards), the phase's main panel, and the phase's main button pinned at
  the bottom.
- **Day:** picking an amount is local UI state; "Lock in" sends it.
- **Rejoining:** the room code goes into the URL (`?room=`), so a reload rejoins the same
  seat. Joining a started game shows a seat picker.
- **Leaving:** "Leave game" and "Back to main screen" send `leave_game` and forget the seat.

## Hosting

LAN-only by design: it is an in-person social game. No accounts, database or cloud. A possible
later addition is a QR code on the host screen that points to its LAN address.
