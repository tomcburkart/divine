// Thin view/controller: renders server state and forwards actions. No game rules here.
type Json = Record<string, any>;

const app = document.getElementById("app")!;
let ws: WebSocket | null = null;
let you: string | null = null;
let players: Json[] = [];
let view: Json | null = null;
let error = "";

function esc(s: unknown): string {
  return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function send(msg: Json): void {
  ws?.send(JSON.stringify({ v: 1, ...msg }));
}

function connect(roomId: string, name: string): void {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws/${roomId}`);
  ws.onopen = () => send({ type: "join_game", name, player_id: sessionStorage.getItem(`pid-${roomId}`) });
  ws.onmessage = (ev) => {
    const m: Json = JSON.parse(ev.data);
    error = "";
    if (m.type === "error") error = m.message;
    if (m.you) { you = m.you; sessionStorage.setItem(`pid-${roomId}`, m.you); }
    if (m.players) players = m.players;
    if (m.type === "game_state") view = m;
    render(roomId);
  };
  ws.onclose = () => { error = "disconnected"; render(roomId); };
}

function label(a: Json): string {
  return a.target ? `${a.type} → ${players.find((p) => p.id === a.target)?.name ?? a.target}` : a.type;
}

function render(roomId: string): void {
  let html = `<p>Room <b>${esc(roomId)}</b></p><p class="err">${esc(error)}</p>`;
  if (!view) {
    html += "<ul>" + players.map((p) => `<li>${esc(p.name)} ${p.ready ? "✔" : ""}</li>`).join("") + "</ul>";
    html += `<button id="ready">Ready</button>`;
  } else {
    const s = view.state;
    html += `<p>Round ${s.round} · beacon ${s.beacon}/${s.beacon_goal} · ${esc(s.status)}</p>`;
    html += "<ul>" + s.players.map((p: Json) =>
      `<li>${esc(p.name)}${p.id === you ? " (you)" : ""}${p.id === s.current_player_id ? " ◀" : ""}: supplies ${p.supplies}, health ${p.health}</li>`).join("") + "</ul>";
    html += view.legal_actions.map((a: Json, i: number) => `<button data-i="${i}">${esc(label(a))}</button>`).join("");
    html += `<pre>${esc(s.log.slice(-8).join("\n"))}</pre>`;
  }
  app.innerHTML = html;
  document.getElementById("ready")?.addEventListener("click", () => send({ type: "ready" }));
  app.querySelectorAll<HTMLButtonElement>("button[data-i]").forEach((b) =>
    b.addEventListener("click", () => send({ type: "player_action", action: view!.legal_actions[Number(b.dataset.i)] })));
}

function lobby(): void {
  const initial = new URLSearchParams(location.search).get("room") ?? "";
  app.innerHTML = `<input id="name" placeholder="Your name"><br>
    <button id="create">Create game</button><br>
    <input id="room" placeholder="Room code" value="${esc(initial)}"><button id="join">Join</button>`;
  const name = () => (document.getElementById("name") as HTMLInputElement).value || "Player";
  document.getElementById("create")!.onclick = async () => {
    const r = await (await fetch("/api/rooms", { method: "POST" })).json();
    connect(r.room_id, name());
  };
  document.getElementById("join")!.onclick = () =>
    connect((document.getElementById("room") as HTMLInputElement).value.trim().toUpperCase(), name());
}

lobby();
