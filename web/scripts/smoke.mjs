// Smoke test for static mode, in Node: does the shipped divine.zip run under the shipped
// Pyodide, exactly like under CPython? Run `npm run smoke` after scripts/build_static.py (which writes ../site).
//
// 1. A whole scripted game under Pyodide must end in the same state as under CPython.
// 2. One session through BrowserHost (the host phone's hub), JSON in and out.
// 3. Pairing codes survive the round trip through codec.js.

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { loadPyodide } from "pyodide";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const dist = resolve(root, process.env.DIVINE_SITE ?? "site");

// The same game under both interpreters: every god plays the steward strategy.
const GAME = `
import hashlib, json
from divine.engine import Game, state_to_dict
from divine.scenarios import DEFAULT
from divine.simulate import play_game, team_agents
roster = [f"p{i}" for i in range(4)]
game = Game([(p, p.upper()) for p in roster], DEFAULT, seed=2024, difficulty=6)
play_game(game, team_agents(DEFAULT, ["steward"], roster, 2024))
state = json.dumps(state_to_dict(game.state), sort_keys=True)
print(game.state.status.value, game.state.day, hashlib.sha256(state.encode()).hexdigest())
`;

function step(name, fn) {
  return Promise.resolve(fn()).then(() => console.log(`ok   ${name}`));
}

const pyodide = await loadPyodide();
pyodide.unpackArchive(new Uint8Array(readFileSync(resolve(dist, "divine.zip"))), "zip", { extractDir: "/home/pyodide/divine-app" });
pyodide.runPython("import sys; sys.path.insert(0, '/home/pyodide/divine-app')");

await step("a scripted game ends identically under Pyodide and CPython", () => {
  let out = "";
  pyodide.setStdout({ batched: (line) => { out += line + "\n"; } });
  pyodide.runPython(GAME);
  const cpython = execFileSync("uv", ["run", "--quiet", "python", "-c", GAME], { cwd: root, encoding: "utf8" });
  assert.equal(out.trim(), cpython.trim());
  console.log(`     ${out.trim()}`);
});

await step("BrowserHost: join, start, act, save, restore, resume", () => {
  const { BrowserHost } = pyodide.pyimport("divine.server.browser_host");
  const msgs = (json) => JSON.parse(json).filter((o) => o.msg).map((o) => o.msg);
  const host = BrowserHost(JSON.parse(readFileSync(resolve(dist, "scenario.json"), "utf8")).id);
  const room = host.create_room();
  assert.equal(msgs(host.open("me"))[0].room_id, room);
  msgs(host.open("phone-1"));
  const me = msgs(host.receive("me", JSON.stringify({ type: "join_game", name: "Ann" })))[0].you;
  msgs(host.receive("phone-1", JSON.stringify({ type: "join_game", name: "Bo" })));
  host.receive("me", JSON.stringify({ type: "ready" }));
  const started = msgs(host.receive("phone-1", JSON.stringify({ type: "ready" })));
  const state = started.find((m) => m.type === "game_state");
  assert.equal(state.view.phase, "choose");
  const choose = state.legal_actions.find((a) => a.type === "ChooseCharacter");
  msgs(host.receive("phone-1", JSON.stringify({ type: "player_action", action: choose })));

  const again = BrowserHost("exile");
  assert.equal(again.restore(host.snapshot()), room);
  again.open("me");
  const back = msgs(again.receive("me", JSON.stringify({ type: "join_game", player_id: me })));
  assert.ok(back.find((m) => m.type === "game_state").paused);
  const resumed = msgs(again.resume()).find((m) => m.type === "game_state");
  assert.equal(resumed.paused, false);
});

await step("pairing codes round-trip", async () => {
  const { encodeCode, decodeCode } = await import(resolve(root, "src/divine/web/static/codec.js"));
  const sdp = "v=0\r\no=- 46117 2 IN IP4 127.0.0.1\r\ns=-\r\nt=0 0\r\na=group:BUNDLE 0\r\n" +
    "m=application 9 UDP/DTLS/SCTP webrtc-datachannel\r\nc=IN IP4 0.0.0.0\r\n" +
    "a=candidate:1 1 udp 2113937151 3f4a-example.local 54321 typ host generation 0\r\n".repeat(3);
  const code = await encodeCode("invite", sdp);
  assert.match(code, /^DV1\.o\.[A-Za-z0-9_-]+$/);
  assert.equal(await decodeCode(code, "invite"), sdp);
  await assert.rejects(decodeCode(code, "answer"), /invite/);
  await assert.rejects(decodeCode("hello", "invite"), /doesn't look like/);
});
