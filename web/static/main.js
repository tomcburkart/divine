"use strict";
const app = document.getElementById("app");
let ws = null;
let roomId = "";
let myName = "";
let seats = [];
let view = null;
let legal = [];
let you = null;
let error = "";
function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}
function send(msg) {
    ws?.send(JSON.stringify({ v: 2, ...msg }));
}
const pidKey = (room) => `pid-${room}`;
// --- Joining -------------------------------------------------------------------------------
async function enterRoom(code) {
    roomId = code;
    const info = await (await fetch(`/api/rooms/${code}`)).json();
    if (!info.exists)
        return home(`No room called ${code}.`);
    const stored = sessionStorage.getItem(pidKey(code));
    if (!info.started)
        return connect(stored);
    const free = info.players.filter((p) => !p.connected);
    if (free.some((p) => p.id === stored))
        return connect(stored);
    seatPicker(free);
}
function seatPicker(free) {
    app.innerHTML = `<h2>Room ${esc(roomId)} is already playing</h2>` + (free.length
        ? `<p>Pick the god you are taking over:</p>` +
            free.map((p) => `<button data-seat="${esc(p.id)}">${esc(p.name)}</button>`).join("")
        : `<p>No free seats right now.</p><button id="retry">Check again</button>`);
    app.querySelectorAll("button[data-seat]").forEach((b) => b.addEventListener("click", () => connect(b.dataset.seat)));
    document.getElementById("retry")?.addEventListener("click", () => enterRoom(roomId));
}
function connect(playerId) {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws/${roomId}`);
    ws.onopen = () => send({ type: "join_game", name: myName, player_id: playerId });
    ws.onmessage = (ev) => {
        const m = JSON.parse(ev.data);
        error = m.type === "error" ? m.message : "";
        if (m.you) {
            you = m.you;
            sessionStorage.setItem(pidKey(roomId), m.you);
        }
        if (m.players)
            seats = m.players;
        if (m.seats)
            seats = m.seats;
        if (m.type === "game_state") {
            view = m.view;
            legal = m.legal_actions;
        }
        render();
    };
    ws.onclose = () => { ws = null; error = "Disconnected."; render(); };
}
// --- Helpers -------------------------------------------------------------------------------
const nameOf = (id) => view?.players.find((p) => p.id === id)?.name ?? id;
const connected = (id) => seats.find((p) => p.id === id)?.connected ?? false;
/** Legal actions (with their index) matching a predicate. */
function acts(pred) {
    return legal.map((a, i) => [a, i]).filter(([a]) => pred(a));
}
function btn(i, label, opts = {}) {
    const confirm = opts.confirm ? ` data-confirm="${esc(opts.confirm)}"` : "";
    return `<button data-i="${i}" class="${opts.cls ?? ""}"${confirm}>${esc(label)}</button>`;
}
function picker(label, options, text) {
    if (!options.length)
        return "";
    return `<select data-pick><option value="">${esc(label)}</option>` +
        options.map(([a, i]) => `<option value="${i}">${esc(text(a))}</option>`).join("") + `</select>`;
}
function faithDots(faith, max) {
    return `<span class="faith" title="${faith}/${max} faith">${"●".repeat(faith)}${"○".repeat(Math.max(0, max - faith))}</span>`;
}
function cardHtml(c, actions = "") {
    if (c.hidden)
        return `<div class="card hidden"><b>?</b><small>hidden ${esc(c.kind)}</small></div>`;
    const tag = c.provides ? ` · ${esc(c.provides)}` : "";
    const priv = c.private ? ` <span class="badge">private</span>` : "";
    return `<div class="card ${esc(c.kind)}"><b>${esc(c.name)}${priv}</b><small>${esc(c.kind)}${tag}</small>` +
        (c.text ? `<p>${esc(c.text)}</p>` : "") + (actions ? `<div class="acts">${actions}</div>` : "") + `</div>`;
}
const needs = (reqs) => reqs.map((r) => `${r.count}× ${r.tag}`).join(", ");
// --- Rendering -----------------------------------------------------------------------------
function render() {
    let html = `<p class="room">Room <b>${esc(roomId)}</b></p>`;
    if (error) {
        html += `<p class="err">${esc(error)}</p>`;
        if (!ws)
            html += `<button id="reconnect">Reconnect</button>`;
    }
    html += view ? game(view) : lobby();
    app.innerHTML = html;
    bind();
}
function lobby() {
    const meReady = seats.find((p) => p.id === you)?.ready;
    return `<p>Others can join with code <b>${esc(roomId)}</b> or at <code>${esc(location.origin)}/?room=${esc(roomId)}</code></p>` +
        `<ul>${seats.map((p) => `<li>${esc(p.name)}${p.id === you ? " (you)" : ""} ${p.ready ? "✔" : "…"}</li>`).join("")}</ul>` +
        (meReady ? `<p>Waiting for everyone to be ready…</p>` : `<button id="ready" class="primary">Ready</button>`);
}
function game(v) {
    const me = v.players.find((p) => p.id === v.you);
    const phase = v.phase === "day" ? "Day: gathering" : v.phase === "evening" ? "Evening: preparation" : "Game over";
    let html = `<header><h2>Day ${v.day} of ${v.days}</h2><span>${phase}</span></header>`;
    if (v.status !== "in_progress") {
        html += `<div class="banner ${esc(v.status)}">${v.status === "won" ? "The gods return to the Pantheon. You win!" : "Every god turned mortal. You lose."}</div>`;
    }
    else if (me.mortal) {
        html += `<div class="banner lost">You have turned mortal. Watch, and hope the others restore you.</div>`;
    }
    if (v.last_event)
        html += `<section class="event"><small>Last night</small><b>${esc(v.last_event.name)}</b> ${esc(v.last_event.text)}</section>`;
    html += `<section class="me"><b>${esc(me.name)}</b>${v.leader_id === me.id ? " ♛" : ""} ${faithDots(me.faith, v.max_faith)}` +
        (me.perk ? `<div><small>${esc(me.perk.name)}: ${esc(me.perk.text)}</small></div>` : "") + `</section>`;
    if (v.phase === "day")
        html += dayPanel(v, me);
    if (v.phase === "evening")
        html += eveningPanel(v);
    else if (me.hand.length)
        html += `<h3>Your cards</h3><div class="cards">${me.hand.map((c) => cardHtml(c)).join("")}</div>`;
    const handover = picker("Make someone else leader…", acts((a) => a.type === "SetLeader"), (a) => nameOf(a.target));
    if (handover)
        html += `<p>${handover}</p>`;
    html += godsList(v);
    html += `<h3>Log <small>(newest first)</small></h3><pre>${esc(v.log.slice(-20).reverse().join("\n"))}</pre>`;
    return html;
}
function dayPanel(v, me) {
    const options = acts((a) => a.type === "Sacrifice");
    if (options.length) {
        return `<section><h3>How much faith will you sacrifice to go gathering?</h3><p>Each point of faith finds one card. Everyone's results are revealed together once all have locked in.</p>` +
            options.map(([a, i]) => btn(i, a.amount === 0 ? "Stay home" : `Sacrifice ${a.amount}`, {
                cls: a.amount === me.faith ? "danger" : "",
                confirm: a.amount === me.faith ? "That is all your faith: you turn mortal before gathering anything. Really?" : undefined,
            })).join("") + `</section>`;
    }
    const waiting = v.players.filter((p) => !p.mortal && !p.locked_in).map((p) => p.name);
    if (me.mortal)
        return "";
    return `<section><p>Locked in: sacrificing <b>${me.plan}</b>. Waiting for ${esc(waiting.join(", "))}.</p></section>`;
}
function eveningPanel(v) {
    const me = v.players.find((p) => p.id === v.you);
    let html = "";
    if (me.hand.length) {
        html += `<h3>Your cards</h3><div class="cards">` + me.hand.map((c) => {
            const own = (a) => a.card === c.uid;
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
            p.requires.map((r) => `<li class="${r.pledged >= r.count ? "done" : ""}">${esc(r.tag)}: ${r.pledged}/${r.count}</li>`).join("") + `</ul>` +
            (p.pledges.length ? `<p>Pledged: ` + p.pledges.map((pl) => {
                const back = acts((a) => a.type === "Unpledge" && a.card === pl.card.uid).map(([, i]) => btn(i, "take back", { cls: "small" })).join("");
                return `${esc(pl.card.name)} (${esc(nameOf(pl.player_id))}) ${back}`;
            }).join(", ") + `</p>` : "") +
            acts((a) => a.type === "AbandonProject").map(([, i]) => btn(i, "Abandon project", { cls: "small" })).join("") + `</section>`;
    }
    else {
        const starts = acts((a) => a.type === "StartProject");
        const project = (id) => v.projects.find((p) => p.id === id);
        html += starts.length
            ? starts.map(([a, i]) => `<div>${btn(i, `Start ${project(a.project).name}`)} <small>${esc(needs(project(a.project).requires))}. ${esc(project(a.project).text)}</small></div>`).join("")
            : `<p><small>No project under way. The leader can start one.</small></p>`;
    }
    const built = v.projects.filter((p) => p.completed);
    if (built.length)
        html += `<p><small>Built: ${built.map((p) => `${esc(p.name)} (${esc(p.text)})`).join("; ")}</small></p>`;
    if (v.loot.length) {
        html += `<h3>Loot</h3><div class="cards">` + v.loot.map((c) => cardHtml(c, acts((a) => a.type === "TakeLoot" && a.card === c.uid).map(([, i]) => btn(i, "Take")).join(""))).join("") + `</div>`;
    }
    const apo = acts((a) => a.type === "Apotheosis");
    if (apo.length)
        html += `<h3>Apotheosis</h3>` + apo.map(([a, i]) => btn(i, `Restore ${nameOf(a.target)} (${v.relics_per_apotheosis} relics)`)).join("");
    const end = acts((a) => a.type === "EndEvening");
    if (end.length) {
        const warn = v.project ? "The unfinished project will be abandoned. End the evening?" : "End the evening and let night fall?";
        html += `<p>${btn(end[0][1], "End evening", { cls: "primary", confirm: warn })}</p>`;
    }
    return html;
}
function godsList(v) {
    return `<h3>Gods</h3><ul class="gods">` + v.players.map((p) => {
        const status = p.mortal ? `<span class="mortal">mortal</span>` : faithDots(p.faith, v.max_faith);
        const lock = v.phase === "day" && !p.mortal ? (p.locked_in ? " ✔ locked in" : " … deciding") : "";
        const cards = p.id === v.you ? "" : p.hand.map((c) => c.hidden ? `?${c.kind}` : c.name).join(", ");
        return `<li><b>${esc(p.name)}</b>${p.id === v.you ? " (you)" : ""}${p.id === v.leader_id ? " ♛" : ""}` +
            `${connected(p.id) ? "" : ` <span class="off">(seat free)</span>`} ${status}<small>${lock}</small>` +
            (p.perk ? `<div><small>${esc(p.perk.name)}</small></div>` : "") +
            (cards ? `<div><small>Cards: ${esc(cards)}</small></div>` : "") + `</li>`;
    }).join("") + `</ul>`;
}
function bind() {
    document.getElementById("ready")?.addEventListener("click", () => send({ type: "ready" }));
    document.getElementById("reconnect")?.addEventListener("click", () => { error = ""; view = null; enterRoom(roomId); });
    app.querySelectorAll("button[data-i]").forEach((b) => b.addEventListener("click", () => {
        if (b.dataset.confirm && !window.confirm(b.dataset.confirm))
            return;
        send({ type: "player_action", action: legal[Number(b.dataset.i)] });
    }));
    app.querySelectorAll("select[data-pick]").forEach((s) => s.addEventListener("change", () => {
        if (s.value)
            send({ type: "player_action", action: legal[Number(s.value)] });
    }));
}
// --- Home ----------------------------------------------------------------------------------
function home(message = "") {
    const initial = new URLSearchParams(location.search).get("room") ?? "";
    app.innerHTML = (message ? `<p class="err">${esc(message)}</p>` : "") +
        `<input id="name" placeholder="Your name" value="${esc(myName)}"><br>
    <button id="create" class="primary">Create game</button><br>
    <input id="room" placeholder="Room code" value="${esc(initial)}"><button id="join">Join</button>`;
    const readName = () => { myName = document.getElementById("name").value.trim() || "Player"; };
    document.getElementById("create").onclick = async () => {
        readName();
        const r = await (await fetch("/api/rooms", { method: "POST" })).json();
        enterRoom(r.room_id);
    };
    document.getElementById("join").onclick = () => {
        readName();
        const code = document.getElementById("room").value.trim().toUpperCase();
        if (code)
            enterRoom(code);
    };
}
home();
