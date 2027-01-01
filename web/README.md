# Web client

Minimal, framework-free TypeScript client. It only renders the hub's state and sends
actions; the rules live in Python.

```bash
cd web && npm install && npm run build   # compiles src/*.ts -> ../src/divine/web/static/*.js
npm run smoke                            # after scripts/build_static.py: static mode under Pyodide
```

- `src/main.ts`: the screens. `scenario.json` tells it how the page is hosted: by a Python
  server (server mode) or by one of the phones (static mode).
- `src/transport.ts`: WebSocket (server mode), WebRTC data channel (a joining phone) or a
  local call (the host phone's own player). Same protocol messages on all three.
- `src/codec.ts`: pairing codes (a compressed WebRTC session description for a QR code).
- `src/pairing.ts`: WebRTC pairing without any server, drawing QR codes and scanning them.
- `src/host.ts`: the host phone. Loads Pyodide and the `divine` package, runs the Python hub
  (`src/divine/server/browser_host.py`) and routes its messages.
- `scripts/smoke.mjs`: runs the shipped `divine.zip` under the shipped Pyodide in Node.

`tsc` compiles each module to its own file and the browser loads them as ES modules, so
there is no bundler. The page (`index.html`, with the styles) and the compiled modules live
inside the Python package, in `src/divine/web/`, so an installed copy of `divine` can serve
them. They are committed, so the server works without Node installed.

`pyodide`, `jsqr` and `qrcode-generator` are exact-pinned npm dependencies. They are not
compiled or bundled: `scripts/build_static.py` copies them into the static site
(see `THIRD-PARTY-NOTICES.md`).
