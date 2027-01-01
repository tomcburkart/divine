# Architecture

```
Engine (pure Python) ← rooms.py ← hub.py ─┬─ app.py (FastAPI, WebSocket)      [server mode]
   ↑            ↑                          └─ browser_host.py (Pyodide)        [static mode]
scenarios/   CLI / simulation / AI agents
                                       Browser client ── WebSocket | WebRTC | local call
```

There are two ways to host, sharing every line of Python:

- **Server mode:** a computer runs `divine server`; phones connect over WebSockets.
- **Static mode:** the website is plain files. One phone hosts: it runs the same Python
  package under Pyodide (CPython compiled to WebAssembly), and the other phones connect to
  it directly over WebRTC data channels, paired by QR codes.

## Engine (`divine.engine`)

No networking, HTTP, UI or database imports. Transition model:
`rules.step(scenario, state, player_id, action) -> new_state`. All state (`GameState`,
`Player`, `Card`, `Project`, …) is frozen dataclasses, so a failed action can never mutate
state. `Game` is a thin facade: `legal_actions(pid)`, `step(pid, action)`, `observe(pid)`,
`replay(...)`, `from_state(...)`.

- **Difficulty** (0–10, `GameState.difficulty`, chosen before the game; the scenario's
  `settings.difficulty` is the default). `new_game` and the event reshuffle use
  `GameRNG.weighted_shuffled`: harmful events get the weight `Settings.harm_weight` =
  `exp(difficulty_step × (d − 5) + player_scaling × (players − 4))`, all others 1,
  so harder games and bigger groups meet bad nights earlier. The deck still holds every card
  once per copy. The first harmless event is then moved to the top: night 1 never hurts.
  Project costs are `Scenario.cost(project, players, difficulty)`: each requirement times
  `1 + cost_step × (d − 5) + cost_scaling × d × (players − 4)`, rounded, at least 1. Rules
  (`_needed`) and views use these scaled costs; `ProjectDef.requires` is the base cost.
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
      (faith loss, card loss) is cancelled. A project with `shelters = n` keeps the harm
      from at most `n` of the event's targets, the weakest first, and several projects add
      up (`_shelter`). Reusable protection is used before single-use protection, and a
      single-use project is removed once it has sheltered anyone.
    - A perk with `uses = n` works `n` times per game; `Player.perk_used` counts them, and
      views send `uses_left`.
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
  picks one, and `scenario.json` (`hub.scenario_info`) gives the page its name, tagline,
  backdrop and hosting mode: the server answers `GET /scenario.json`, and the static build
  writes the file.

Effects are typed fields, not code:
- **events:** `target` (`all`/`random`/`weakest`), `faith`, `draw`, `lose_cards`, and a
  `category` for protection
- **projects:** `cost`, `protects` (categories or `any`), `shelters`, `single_use`,
  `gather_bonus`, `nightly_faith`
- **perks:** `extra_draw` (optionally limited by `extra_draw_min`/`extra_draw_max` faith
  sacrificed), `event_shield`, `consume_bonus`, `uses`

The rules text players see ("One random god loses 2 faith.") is generated in `views.py` from
these fields. Scenario files only contain names, flavour, stories and icons, so the text can
never disagree with the rules. A new effect kind needs a field in `engine/scenario.py`,
handling in `rules.py`, a sentence in `views.py`, and a key in the loader.

**Images.** Each theme has an asset folder next to its file with the same name
(`exile.toml` → `exile/`). The server serves the active theme's folder at `/assets/` (the
static build copies it to `assets/`), and views send image paths relative to it.
- Resources, relics, consumables, perks, projects and events each use their explicit `image` field,
  or else `<section>/<id>.webp` (also `.png`, `.jpg`), or else `<section>/generic.webp`,
  or else nothing, in which case the UI shows the item's emoji `icon`.
- The loader rejects explicit image paths that don't exist.
- `scripts/crop_collage.py` cuts a collage of round pictures on a plain background into one
  round WebP each, named after the event names:
  `uv run scripts/crop_collage.py <collage.png> src/divine/scenarios/exile/events "Name 1" "Name 2" ...`
  The script declares its own dependencies, Pillow and numpy, so the project doesn't need
  them.

**Camp.** The optional `[camp]` section (`CampDef`) describes the theme's camp picture:
- `image`: by default `camp.webp` in the asset folder
- `backdrop`: a wider picture for the menus, by default `camp-wide.webp`
- `fire`: the campfire, as `[x, y]` percentages of the picture. The night glow is drawn
  there, and the gods gather around it.
- `ring`: the radii `[x, y]` (percentages of the picture's width and height) of the ellipse
  the gods stand on with a full camp. The client spreads the seats evenly around it, and
  fewer gods stand closer. The picture's empty clearings are kept free for projects.

The rules never read it. Views pass it to clients (`view.scenario.camp`), and
`scenario.json` has the backdrop. A theme without `[camp]` falls back to the row of
god chips.

**Sprites.** A perk's `sprites` are its poses in the camp: an explicit list, or by default
every picture in `sprites/<perk-id>/`, sorted numerically. The client swaps poses at random
(each pose lasts 2–5 s), makes the figure hover, and falls back to the portrait
when a perk has no sprites. `scripts/cut_sprites.py` cuts a sprite sheet into these files:
- The sheet has one row of poses per character, on white, with labels on the left.
- It removes the white connected to each pose's edge, plus enclosed pockets of flat,
  untinted white. Tinted whites, like clothes and clouds, are kept.
- It puts all of a character's poses on one bottom-centred canvas, so the feet stay put.

  `uv run scripts/cut_sprites.py <sheet.png> src/divine/scenarios/exile/sprites "God of …" …`

`Game` takes the scenario explicitly, and the state records its `scenario_id`.

## Agents

`PlayerAgent.act(observation, legal_actions) -> Action | None`, where `None` passes until the
state changes. `divine.simulate.play_game` runs agents round-robin with no server; once
everyone has passed, the leader moves the game on (`Begin`, `EndNight`, `EndEvening`).

- `RandomAgent` picks any legal action except `EndGame` and `SetLeader`.
- `ScriptedAgent` (`agents/scripted.py`) plays a deterministic `Strategy`: `idle` (never
  gathers or builds), `hoarder` (gathers with the faith above a reserve of 2, never
  pledges), `investor` (gathers down to 1 faith, pledges everything it can) and `steward`
  (the strongest: an investor that values protection by the deaths it prevents, gathers
  for the most cards per faith and feeds the gods whose perk makes food restore more).
  `"investor:2"` sets another reserve, `"investor:lethal=3:efficient=1"` any other field.
  An agent never gives the same food card away twice, so gifts can't bounce forever. All scripted gods share team conventions: revive mortals with
  relics, pool relics, take all loot, feed teammates in danger, hoarders hand building
  materials to builders, and the leader starts the most useful project the team can afford.
  They read only their own observation, the scenario and the team's strategies.
- **Balance benchmark:** `divine simulate --players 2,4,6 --team idle --team steward
  --difficulty 6` prints the share of games won, the gods mortal at the end and the
  projects built for each team and player count (`simulate.benchmark`, in parallel
  processes; games that hit the step limit are reported as timed out). A team lists
  strategies seated in turn. Results, the difficulty calibration and the tuning history are
  in `docs/balance.md`.

## Server (`divine.server`)

Server-authoritative, in either mode: clients only ever see their own view. No rules live
in this package; it connects players to `GameRoom`s.

- **Hub** (`hub.py`): the message logic, with no transport and no FastAPI import, so it runs
  under Pyodide too. `Hub.open(conn_id, room_id)`, `receive(conn_id, msg)` /
  `receive_text` and `close(conn_id)` return a list of outputs: `Send(conn_id, msg)` or
  `Close(conn_id)`. The hub maps connections to seats and decides who gets which message
  (each player their own `state_view`). `close` is safe to call twice. `scenario_info` makes
  the `scenario.json` dict for both modes.
- **FastAPI adapter** (`app.py`, server mode): gives each WebSocket a connection id, feeds
  its messages to the hub and carries out the outputs. Also `POST /api/rooms` (create a
  room), `GET /scenario.json`, the page, `/static/` and the theme's `/assets/`.
- **Browser host** (`browser_host.py`, static mode): `BrowserHost(scenario_id)` wraps a hub
  with one room for `web/src/host.ts`. Everything in and out is a JSON string, so no
  Pyodide proxies leak: `create_room`, `open`/`receive`/`close` (→ `[{"to", "msg"}` or
  `{"to", "close": true}]`), `snapshot`, `restore` and `resume`.
- **Protocol** (`protocol.py`): versioned JSON messages, `"v": 4`.
  - Client to hub: `join_game {name, player_id?}`, `ready`,
    `set_difficulty {difficulty}` (only the first seat, only before the start),
    `player_action {action}`, `leave_game`.
  - Hub to client: `room_info {room_id, started, players, difficulty, paused}` (sent as soon
    as a connection opens, and again to connections that haven't joined whenever the seats
    change), `player_joined` (sent for every lobby change, with `players`, `difficulty`
    and `paused`), `player_left`, `game_started`,
    `game_state {view, legal_actions, seats, paused}`, `error`.
- **Rooms** (`rooms.py`): in memory. Room players are the seats, in join order. The first to
  join is seat 0, and therefore the initial leader.
  - **Snapshots:** `GameRoom.to_dict()` / `from_dict()` save and restore a room: seats,
    seed, difficulty, and the game as `state_to_dict` plus its action history. A snapshot
    holds hidden information, so it never goes to a client. Only static mode uses them:
    the host phone saves one after every change.
  - **Pause:** a restored room starts with every seat free and `paused` set, and
    `_maintain()` does nothing while paused, so nobody is moved for while the others
    reconnect. `resume()` (the host's Continue) ends the pause; in a lobby it also drops
    seats nobody came back to.
- **Seats.** After the start no new seats can be added. A disconnected seat is free, and
  `join_game` with a free seat's `player_id` takes it over. There is no auth; we rely on
  players' good intent. The browser remembers its player id in `sessionStorage` (the
  static host keeps its own with the saved game), and `room_info` tells it whether its seat
  is free, or which seats a newcomer can pick.
- **`GameRoom._maintain()`** runs after every change, issuing moves on behalf of absent
  players through `Game.step` (recorded in the history, so replay still works):
  - If the leader's seat is free, a random connected god becomes leader via `SetLeader`.
  - Every disconnected god who still owes a day plan locks in `Sacrifice(0)`. This covers
    both gods absent at dawn and gods who drop out mid-day.

## Distribution

- **Package:** the wheel holds the engine, server, themes with their artwork, and the web
  client (`src/divine/web/`), so `uvx --from git+<repo> divine server` or an installed copy
  serves the whole game. `app.py` finds the client next to itself.
- **Docker:** `Dockerfile` (Python slim, non-root user) installs the package; the
  `docker.yml` workflow builds it for amd64 and arm64 and pushes it to GHCR (`latest` from
  `main`, versions from `v*` tags).
- **Join address:** `divine server` passes the address others should open
  (`DIVINE_PUBLIC_URL`, otherwise the detected LAN address, none inside a container) to
  `create_app(public_url=...)`; `/scenario.json` returns it as `url`, and the lobby shows it
  instead of `localhost`.
- **Static website:** `scripts/build_static.py` (standard library only, after
  `npm ci && npm run build`) writes `site/`:
  - the page and its compiled modules, and the QR libraries in `static/vendor/`
    (`qrcode.mjs` from qrcode-generator, `jsQR.js`)
  - Pyodide's five core files in `pyodide/` (no extra Python packages are needed)
  - the theme's pictures in `assets/`, and `scenario.json` with `mode: "static"`
  - `divine.zip`: the package without `web/`, `cli/` and `server/app.py`. Each theme's
    pictures are zero-byte stubs with the same names inside it: the loader only checks
    that image files exist, so the paths come out exactly as from the real package, and
    the pictures aren't downloaded twice.
  - `licenses/` (with `web/THIRD-PARTY-NOTICES.md`) and `.nojekyll`

  The `pages.yml` workflow builds it on every push to `main` and deploys it to GitHub
  Pages. `ci.yml` checks that the committed `main.js` etc. match the TypeScript, and runs
  `npm run smoke` (`web/scripts/smoke.mjs`): a whole scripted game must end in the same
  state under the shipped Pyodide as under CPython; a `BrowserHost` session goes through
  save, restore and resume; and pairing codes round-trip.

## Frontend (`web/` and `src/divine/web/`)

Framework-free TypeScript in ES modules, compiled by `tsc` alone (no bundler) to the
committed `src/divine/web/static/*.js`, which the browser loads natively. The page and the
build output sit inside the Python package so an installed copy can serve them. Every URL is
relative (`static/main.js`, `assets/…`, `scenario.json`, `api/rooms`, `ws/…`), so the site
also works in a sub-folder like `https://<user>.github.io/divine/`.
- **`main.ts`**: the screens. At startup it reads `scenario.json`: `mode: "server"` shows
  Create / Join by code, `mode: "static"` shows Host a game / Join a game.
- **`transport.ts`**: one `Transport` interface (`send`, `close`, `onmessage`, `onclose`)
  with `WsTransport` (server mode), `PeerTransport` (a joining phone's WebRTC data
  channel) and `LocalTransport` (the host phone's own player, calling the in-browser hub).
  Every connection starts with `room_info`, so joining works the same everywhere. Data
  channel messages are split into 16,000-character chunks (`+` more follows, `.` last).
  `PROTOCOL_VERSION` lives here.
- **`codec.ts`** (no DOM, tested in Node): pairing codes, `DV1.o.<data>` for an invite
  (WebRTC offer) and `DV1.a.<data>` for an answer; `<data>` is the SDP, deflated
  (`CompressionStream`) and base64url-encoded, about 640 characters (a version 16 QR
  code). Decoding the wrong kind gives a message fit for the player.
- **`pairing.ts`**: WebRTC with `iceServers: []`: no STUN or TURN, the phones share a
  network. An `Invite` is an offer with a data channel, encoded once ICE gathering is
  complete (3 s at most); `accept(answer)` waits up to 15 s for the channel to open.
  `answerInvite` is the joining side. `qrSvg` draws codes, and `scan()` is a full-screen
  camera overlay (jsQR, about 8 frames a second) outside `#app`, so re-renders don't
  disturb it, with a paste box as the fallback. The QR libraries load on first use.
- **`host.ts`** (loaded only by the host phone): `Host.start` loads Pyodide and
  `divine.zip`, then creates a `BrowserHost`. It routes the hub's outputs to data channels
  and to the local transport, pairs phones (one invite at a time; a new one is prepared as
  soon as one is used), and saves `snapshot()` to `localStorage` (`divine-host`) after
  every call. A dropped peer (channel closed, or connection failed or interrupted for
  10 s) is closed in the hub, which frees its seat.
- **Staying connected:** every phone holds a Screen Wake Lock while connected (taken again
  when the page becomes visible), and the host page warns before it is closed. Styles are inline in `src/divine/web/index.html`, with colour tokens re-themed per phase via `body[data-phase]`.
- **The camp scene** (`campScene`) places each god on the ring around the fire
  (`ringSpot`). A `.spot` is the point under the god's feet and makes no stacking
  context, so gods further back are drawn behind those in front (`--z`) and every name
  stays on top. A phase tint
  (`.camp-tint`, multiply blend) and the fire glow (`.camp-fire`, screen blend) do the
  lighting.
- **Sprites** (`figure`) are scaled from their natural pixel height by one factor tied to
  the camp's width (`--sprite-k`), so all characters keep their relative sizes. Pose swaps
  change `img.src` on a timer, without re-rendering. Each god's pose and when it ends
  (`poseOf`) survive re-renders, so a server update doesn't make everyone change at once; the hover is a CSS animation with a
  different phase per seat.
- **The menus** draw the theme's backdrop through `body::before` and the CSS variable
  `--backdrop`, set from `scenario.json` at startup.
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
- **Rejoining:** in server mode the room code goes into the URL (`?room=`), so a reload
  rejoins the same seat. In static mode a dropped phone pairs again (the host's ☰ →
  Pair a phone) and gets its seat back. Joining a started game shows a seat picker, which
  updates as seats come free.
- **Pausing:** while `paused` is set, a banner says so; the host's has the Continue button,
  and the host's pairing panel stays open.
- **Leaving:** "Leave game" and "Back to main screen" send `leave_game` and forget the seat.
  On the host phone the button is "Stop hosting", which ends the game for everyone and
  forgets the saved game.

## Hosting

In-person play only: every phone is in the same room, on the same network. No accounts, no
database, no cloud backend.
- **Static mode** is plain files on GitHub Pages (HTTPS, which the camera needs). Pairing
  uses no signalling server and no STUN or TURN; the phones connect directly, usually via
  mDNS (`….local`) host candidates. Networks that keep devices apart (guest or hotel
  Wi-Fi) can't work, in either mode. The host phone holds the full game state (the owner
  accepted this), and it is the single point of failure; saved games and the pause cover
  reloads.
- **Server mode** needs a computer on the network running `divine server`.
