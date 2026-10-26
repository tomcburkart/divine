# Divine

A comical cooperative survival game for a group in one room, each on their own phone. Gods
exiled from the Pantheon must survive on earth with only one perk each, sacrificing their
faith to gather what they need and building shelters against whatever the night brings.
Everyone plays in the browser; one computer on the same Wi-Fi hosts the game. No accounts,
no internet needed once it is installed.

Divine is similar to the tabletop board game [Ravine](https://playravine.com/) by Stellar
Factory; if you like this, go play theirs. Divine is an independent, non-commercial fan
project with its own setting, names, texts and art, and is not affiliated with or endorsed
by Stellar Factory.

## Play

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

`uv run divine server` from a checkout works like the commands under **Play**. No database,
accounts or cloud are needed; rooms live in memory.

### Status

Milestone 2: the full night → day → evening cycle is playable end to end on phones, with
the default "The Exile" theme (`src/divine/scenarios/exile.toml`); run another theme with
`uv run divine --scenario path/to/theme.toml server`. See `docs/game-design.md` and
`docs/architecture.md`. The web client source is in `web/`; the page and the compiled client
are in `src/divine/web/` (committed, so no Node is needed to run it). Balance numbers and the
difficulty calibration are in `docs/balance.md`.

## License

- **Code:** [MIT](LICENSE).
- **Game content and artwork** (the themes in `src/divine/scenarios/`: card and event
  texts, names and the pictures in their asset folders): [CC BY-NC 4.0](LICENSE-CONTENT).
  Share and adapt them freely, but not commercially, and credit Divine.
