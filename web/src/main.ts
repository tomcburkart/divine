// Thin view/controller: renders the server's per-player view and forwards the server-supplied
// legal actions. No game rules here.
type Json = Record<string, any>;

const app = document.getElementById("app")!;
let ws: WebSocket | null = null;
let roomId = "";
let myName = "";
let seats: Json[] = [];
let view: Json | null = null;
let legal: Json[] = [];
let you: string | null = null;
let error = "";

function esc(s: unknown): string {
  return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function send(msg: Json): void {
  ws?.send(JSON.stringify({ v: 2, ...msg }));
}

const pidKey = (room: string) => `pid-${room}`;

// --- Joining -------------------------------------------------------------------------------

async function enterRoom(code: string): Promise<void> {
  roomId = code;
  const info: Json = await (await fetch(`/api/rooms/${code}`)).json();
  if (!info.exists) return home(`No room called ${code}.`);
  const stored = sessionStorage.getItem(pidKey(code));
  if (!info.started) return connect(stored);
  const free: Json[] = info.players.filter((p: Json) => !p.connected);
  if (free.some((p) => p.id === stored)) return connect(stored);
  seatPicker(free);
}

function seatPicker(free: Json[]): void {
  app.innerHTML = `<h2>Room ${esc(roomId)} is already playing</h2>` + (free.length
    ? `<p>Pick the god you are taking over:</p>` +
      free.map((p) => `<button data-seat="${esc(p.id)}">${esc(p.name)}</button>`).join("")
    : `<p>No free seats right now.</p><button id="retry">Check again</button>`);
  app.querySelectorAll<HTMLButtonElement>("button[data-seat]").forEach((b) =>
    b.addEventListener("click", () => connect(b.dataset.seat!)));
  document.getElementById("retry")?.addEventListener("click", () => enterRoom(roomId));
}

function connect(playerId: string | null): void {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws/${roomId}`);
  ws.onopen = () => send({ type: "join_game", name: myName, player_id: playerId });
  ws.onmessage = (ev) => {
    const m: Json = JSON.parse(ev.data);
    error = m.type === "error" ? m.message : "";
    if (m.you) { you = m.you; sessionStorage.setItem(pidKey(roomId), m.you); }
    if (m.players) seats = m.players;
    if (m.seats) seats = m.seats;
    if (m.type === "game_state") { view = m.view; legal = m.legal_actions; }
    render();
  };
  ws.onclose = () => { ws = null; error = "Disconnected."; render(); };
}

// --- Helpers -------------------------------------------------------------------------------

const nameOf = (id: string) => view?.players.find((p: Json) => p.id === id)?.name ?? id;
const connected = (id: string) => seats.find((p) => p.id === id)?.connected ?? false;

/** Legal actions (with their index) matching a predicate. */
function acts(pred: (a: Json) => boolean): [Json, number][] {
  return legal.map((a, i) => [a, i] as [Json, number]).filter(([a]) => pred(a));
}

function btn(i: number, label: string, opts: { cls?: string; confirm?: string } = {}): string {
  const confirm = opts.confirm ? ` data-confirm="${esc(opts.confirm)}"` : "";
  return `<button data-i="${i}" class="${opts.cls ?? ""}"${confirm}>${esc(label)}</button>`;
}

function picker(label: string, options: [Json, number][], text: (a: Json) => string): string {
  if (!options.length) return "";
  return `<select data-pick><option value="">${esc(label)}</option>` +
    options.map(([a, i]) => `<option value="${i}">${esc(text(a))}</option>`).join("") + `</select>`;
}

function faithDots(faith: number, max: number): string {
  return `<span class="faith" title="${faith}/${max} faith">${"●".repeat(faith)}${"○".repeat(Math.max(0, max - faith))}</span>`;
}

function cardHtml(c: Json, actions = ""): string {
  if (c.hidden) return `<div class="card hidden"><b>?</b><small>hidden ${esc(c.kind)}</small></div>`;
  const tag = c.provides ? ` · ${esc(c.provides)}` : "";
  const priv = c.private ? ` <span class="badge">private</span>` : "";
  return `<div class="card ${esc(c.kind)}"><b>${esc(c.name)}${priv}</b><small>${esc(c.kind)}${tag}</small>` +
    (c.text ? `<p>${esc(c.text)}</p>` : "") + (actions ? `<div class="acts">${actions}</div>` : "") + `</div>`;
}

const needs = (reqs: Json[]) => reqs.map((r) => `${r.count}× ${r.tag}`).join(", ");

// --- Rendering -----------------------------------------------------------------------------

function render(): void {
  let html = `<p class="room">Room <b>${esc(roomId)}</b></p>`;
  if (error) {
    html += `<p class="err">${esc(error)}</p>`;
    if (!ws) html += `<button id="reconnect">Reconnect</button>`;
  }
  html += view ? game(view) : lobby();
  app.innerHTML = html;
  bind();
}

function lobby(): string {
  const meReady = seats.find((p) => p.id === you)?.ready;
  return `<p>Others can join with code <b>${esc(roomId)}</b> or at <code>${esc(location.origin)}/?room=${esc(roomId)}</code></p>` +
    `<ul>${seats.map((p) => `<li>${esc(p.name)}${p.id === you ? " (you)" : ""} ${p.ready ? "✔" : "…"}</li>`).join("")}</ul>` +
    (meReady ? `<p>Waiting for everyone to be ready…</p>` : `<button id="ready" class="primary">Ready</button>`);
}

function game(v: Json): string {
  const me: Json = v.players.find((p: Json) => p.id === v.you);
  const phase = v.phase === "day" ? "Day: gathering" : v.phase === "evening" ? "Evening: preparation" : "Game over";
  let html = `<header><h2>Day ${v.day} of ${v.days}</h2><span>${phase}</span></header>`;
  if (v.status !== "in_progress") {
    html += `<div class="banner ${esc(v.status)}">${v.status === "won" ? "The gods return to the Pantheon. You win!" : "Every god turned mortal. You lose."}</div>`;
  } else if (me.mortal) {
    html += `<div class="banner lost">You have turned mortal. Watch, and hope the others restore you.</div>`;
  }
  if (v.last_event) html += `<section class="event"><small>Last night</small><b>${esc(v.last_event.name)}</b> ${esc(v.last_event.text)}</section>`;

  html += `<section class="me"><b>${esc(me.name)}</b>${v.leader_id === me.id ? " ♛" : ""} ${faithDots(me.faith, v.max_faith)}` +
    (me.perk ? `<div><small>${esc(me.perk.name)}: ${esc(me.perk.text)}</small></div>` : "") + `</section>`;

  if (v.phase === "day") html += dayPanel(v, me);
  if (v.phase === "evening") html += eveningPanel(v);
  else if (me.hand.length) html += `<h3>Your cards</h3><div class="cards">${me.hand.map((c: Json) => cardHtml(c)).join("")}</div>`;

  const handover = picker("Make someone else leader…", acts((a) => a.type === "SetLeader"), (a) => nameOf(a.target));
  if (handover) html += `<p>${handover}</p>`;
  html += godsList(v);
  html += `<h3>Log <small>(newest first)</small></h3><pre>${esc(v.log.slice(-20).reverse().join("\n"))}</pre>`;
  return html;
}

function dayPanel(v: Json, me: Json): string {
  const options = acts((a) => a.type === "Sacrifice");
  if (options.length) {
    return `<section><h3>How much faith will you sacrifice to go gathering?</h3><p>Each point of faith finds one card. Everyone's results are revealed together once all have locked in.</p>` +
      options.map(([a, i]) => btn(i, a.amount === 0 ? "Stay home" : `Sacrifice ${a.amount}`, {
        cls: a.amount === me.faith ? "danger" : "",
        confirm: a.amount === me.faith ? "That is all your faith: you turn mortal before gathering anything. Really?" : undefined,
      })).join("") + `</section>`;
  }
  const waiting = v.players.filter((p: Json) => !p.mortal && !p.locked_in).map((p: Json) => p.name);
  if (me.mortal) return "";
  return `<section><p>Locked in: sacrificing <b>${me.plan}</b>. Waiting for ${esc(waiting.join(", "))}.</p></section>`;
}

function eveningPanel(v: Json): string {
  const me: Json = v.players.find((p: Json) => p.id === v.you);
  let html = "";
  if (me.hand.length) {
    html += `<h3>Your cards</h3><div class="cards">` + me.hand.map((c: Json) => {
      const own = (a: Json) => a.card === c.uid;
      const buttons = acts((a) => own(a) && a.type === "Consume").map(([, i]) => btn(i, `Eat (+${c.faith})`)).join("") +
        acts((a) => own(a) && a.type === "Pledge").map(([, i]) => btn(i, "Pledge")).join("") +
        picker("Give to…", acts((a) => own(a) && a.type === "GiveCard"), (a) => nameOf(a.target));
      return cardHtml(c, buttons);
    }).join("") + `</div>`;
  }

  html += `<h3>Project</h3>`;
  if (v.project) {
    const p = v.project;
    html += `<section class="project"><b>${esc(p.name)}</b> <small>${esc(p.text)}</small><ul>` +
      p.requires.map((r: Json) => `<li class="${r.pledged >= r.count ? "done" : ""}">${esc(r.tag)}: ${r.pledged}/${r.count}</li>`).join("") + `</ul>` +
      (p.pledges.length ? `<p>Pledged: ` + p.pledges.map((pl: Json) => {
        const back = acts((a) => a.type === "Unpledge" && a.card === pl.card.uid).map(([, i]) => btn(i, "take back", { cls: "small" })).join("");
        return `${esc(pl.card.name)} (${esc(nameOf(pl.player_id))}) ${back}`;
      }).join(", ") + `</p>` : "") +
      acts((a) => a.type === "AbandonProject").map(([, i]) => btn(i, "Abandon project", { cls: "small" })).join("") + `</section>`;
  } else {
    const starts = acts((a) => a.type === "StartProject");
    const project = (id: string) => v.projects.find((p: Json) => p.id === id);
    html += starts.length
      ? starts.map(([a, i]) => `<div>${btn(i, `Start ${project(a.project).name}`)} <small>${esc(needs(project(a.project).requires))}. ${esc(project(a.project).text)}</small></div>`).join("")
      : `<p><small>No project under way. The leader can start one.</small></p>`;
  }
  const built = v.projects.filter((p: Json) => p.completed);
  if (built.length) html += `<p><small>Built: ${built.map((p: Json) => `${esc(p.name)} (${esc(p.text)})`).join("; ")}</small></p>`;

  if (v.loot.length) {
    html += `<h3>Loot</h3><div class="cards">` + v.loot.map((c: Json) =>
      cardHtml(c, acts((a) => a.type === "TakeLoot" && a.card === c.uid).map(([, i]) => btn(i, "Take")).join(""))).join("") + `</div>`;
  }
  const apo = acts((a) => a.type === "Apotheosis");
  if (apo.length) html += `<h3>Apotheosis</h3>` + apo.map(([a, i]) => btn(i, `Restore ${nameOf(a.target)} (${v.relics_per_apotheosis} relics)`)).join("");

  const end = acts((a) => a.type === "EndEvening");
  if (end.length) {
    const warn = v.project ? "The unfinished project will be abandoned. End the evening?" : "End the evening and let night fall?";
    html += `<p>${btn(end[0][1], "End evening", { cls: "primary", confirm: warn })}</p>`;
  }
  return html;
}

function godsList(v: Json): string {
  return `<h3>Gods</h3><ul class="gods">` + v.players.map((p: Json) => {
    const status = p.mortal ? `<span class="mortal">mortal</span>` : faithDots(p.faith, v.max_faith);
    const lock = v.phase === "day" && !p.mortal ? (p.locked_in ? " ✔ locked in" : " … deciding") : "";
    const cards = p.id === v.you ? "" : p.hand.map((c: Json) => c.hidden ? `?${c.kind}` : c.name).join(", ");
    return `<li><b>${esc(p.name)}</b>${p.id === v.you ? " (you)" : ""}${p.id === v.leader_id ? " ♛" : ""}` +
      `${connected(p.id) ? "" : ` <span class="off">(seat free)</span>`} ${status}<small>${lock}</small>` +
      (p.perk ? `<div><small>${esc(p.perk.name)}</small></div>` : "") +
      (cards ? `<div><small>Cards: ${esc(cards)}</small></div>` : "") + `</li>`;
  }).join("") + `</ul>`;
}

function bind(): void {
  document.getElementById("ready")?.addEventListener("click", () => send({ type: "ready" }));
  document.getElementById("reconnect")?.addEventListener("click", () => { error = ""; view = null; enterRoom(roomId); });
  app.querySelectorAll<HTMLButtonElement>("button[data-i]").forEach((b) =>
    b.addEventListener("click", () => {
      if (b.dataset.confirm && !window.confirm(b.dataset.confirm)) return;
      send({ type: "player_action", action: legal[Number(b.dataset.i)] });
    }));
  app.querySelectorAll<HTMLSelectElement>("select[data-pick]").forEach((s) =>
    s.addEventListener("change", () => {
      if (s.value) send({ type: "player_action", action: legal[Number(s.value)] });
    }));
}

// --- Home ----------------------------------------------------------------------------------

function home(message = ""): void {
  const initial = new URLSearchParams(location.search).get("room") ?? "";
  app.innerHTML = (message ? `<p class="err">${esc(message)}</p>` : "") +
    `<input id="name" placeholder="Your name" value="${esc(myName)}"><br>
    <button id="create" class="primary">Create game</button><br>
    <input id="room" placeholder="Room code" value="${esc(initial)}"><button id="join">Join</button>`;
  const readName = () => { myName = (document.getElementById("name") as HTMLInputElement).value.trim() || "Player"; };
  document.getElementById("create")!.onclick = async () => {
    readName();
    const r = await (await fetch("/api/rooms", { method: "POST" })).json();
    enterRoom(r.room_id);
  };
  document.getElementById("join")!.onclick = () => {
    readName();
    const code = (document.getElementById("room") as HTMLInputElement).value.trim().toUpperCase();
    if (code) enterRoom(code);
  };
}

home();
