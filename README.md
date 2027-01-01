# Divine

A comical cooperative survival game for a group in one room, each on their own phone. Gods
exiled from the Pantheon must survive on earth with only one perk each, sacrificing their
faith to gather what they need and building shelters against whatever the night brings.
Everyone plays in the browser, on the same Wi-Fi. One phone hosts the game straight from
the website, or a computer runs it. No accounts, no app to install.

Divine is similar to the tabletop board game [Ravine](https://playravine.com/) by Stellar
Factory; if you like this, go play theirs. Divine is an independent, non-commercial fan
project with its own setting, names, texts and art, and is not affiliated with or endorsed
by Stellar Factory.

## Play

### On phones only

Everyone opens **https://tomburkart.com/divine/** on their phone, on the same Wi-Fi.

1. Enter a name. One player taps **Host a game**: their phone runs the game (and they play
   on it too). They pick the difficulty (0–10).
2. Every other player taps **Join a game** and scans the host's invite. Their phone then
   shows a code, and the host taps **Scan their answer** and scans it. That's it: the two
   phones are connected. Repeat for each player.
3. Everyone taps **I'm ready**.

Good to know:
- The host's phone must keep the page open and awake (the page keeps the screen on). If a
  player drops out, the host taps ☰ → **Pair a phone** and they scan again; they get their
  seat back.
- If the host's page reloads, tap **Resume the saved game**. The game waits, paused, while
  everyone pairs again; then the host taps **Continue**.
- Some guest or hotel networks keep phones from seeing each other; then no game can start.
  A phone's own hotspot works.
- Hosting downloads up to 14 MB the first time (Python for the host phone); joining doesn't.

### With a computer

One computer hosts the game; everyone (the host too) plays on their phone or any browser on
the same network.

**With one command.** Install [uv](https://docs.astral.sh/uv/getting-started/installation/),
then:

```bash
uvx --from git+https://github.com/tomcburkart/divine divine server
```

**With Docker.** No Python needed:

```bash
docker run --rm -p 8000:8000 -e DIVINE_PUBLIC_URL=http://192.168.1.20:8000 ghcr.io/tomcburkart/divine
```

Replace `192.168.1.20` with your computer's address on the network (System Settings →
Wi-Fi → Details on a Mac, `ipconfig` on Windows). It is optional; it only tells the lobby
which address to show the others.

**Then:**

1. Open the address the server prints (like `http://192.168.1.20:8000`) on every phone.
   Your computer may ask whether to allow incoming connections: allow them.
2. Enter a name; one player taps **Create a game** and picks the difficulty (0–10).
3. The others enter the 4-character room code and tap **Join**. Everyone taps **I'm ready**.

The game runs in the host's memory: when the server stops, the rooms are gone.

## Develop

### Install

```bash
uv sync
```

### Test / lint

```bash
uv run pytest
uv run ruff check . && uv run mypy
```

### Run

```bash
uv run divine server            # local multiplayer server on 0.0.0.0:8000
uv run divine simulate --games 1000   # balance benchmark of scripted teams
uv run divine play              # terminal hot-seat
```

### The website (static mode)

```bash
cd web && npm ci && npm run build && cd ..   # compile the client, fetch Pyodide and the QR libraries
uv run python scripts/build_static.py        # -> site/
uv run python -m http.server -d site 8080    # open http://localhost:8080 in a few windows
cd web && npm run smoke                      # the shipped Python package under Pyodide, in Node
```

On a desktop, pair the windows with the "paste the code instead" boxes. Phones need HTTPS
for the camera, so test on phones with the published site. Pushing to `main` publishes it
(`.github/workflows/pages.yml`; set the repository's Pages source to "GitHub Actions" once).

`uv run divine server` from a checkout works like the commands under **Play**. No database,
accounts or cloud are needed; rooms live in memory.

### Status

Milestone 2: the full night → day → evening cycle is playable end to end on phones, hosted
by one of the phones or by a computer, with the default "The Exile" theme (`src/divine/scenarios/exile.toml`); run another theme with
`uv run divine --scenario path/to/theme.toml server`. See `docs/game-design.md` and
`docs/architecture.md`. The web client source is in `web/`; the page and the compiled client
are in `src/divine/web/` (committed, so no Node is needed to run it). Balance numbers and the
difficulty calibration are in `docs/balance.md`.

## License

- **Code:** [MIT](LICENSE).
- **Game content and artwork** (the themes in `src/divine/scenarios/`: card and event
  texts, names and the pictures in their asset folders): [CC BY-NC 4.0](LICENSE-CONTENT).
  Share and adapt them freely, but not commercially, and credit Divine.
- **The website** also serves [Pyodide](https://github.com/pyodide/pyodide) (MPL-2.0),
  [jsQR](https://github.com/cozmo/jsQR) (Apache-2.0) and
  [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) (MIT), unchanged; see
  `web/THIRD-PARTY-NOTICES.md`.
