"use strict";
const app = document.getElementById("app");
const toastEl = document.getElementById("toast");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let ws = null;
let roomId = "";
let myName = "";
let seats = [];
let difficulty = 5;
let view = null;
let legal = [];
let you = null;
let lostConnection = false;
let leaving = false;
// Purely local UI state, kept across re-renders.
let sacrificeChoice = null;
let menuOpen = false;
let logOpen = false;
let godOpen = null;
let toastTimer = 0;
const noFx = () => ({ phase: false, newCards: new Set(), faith: new Map(), bars: new Map(), locked: new Set(), newSeats: new Set(), claimed: new Set() });
let fx = noFx();
let prevSeatIds = new Set();
function diff(prev, next) {
    const f = noFx();
    f.phase = !prev || prev.phase !== next.phase || prev.day !== next.day || prev.status !== next.status;
    const seen = new Set();
    for (const p of prev?.players ?? [])
        for (const c of p.hand)
            if (c.uid !== undefined)
                seen.add(c.uid);
    for (const c of prev?.loot ?? [])
        seen.add(c.uid);
    for (const p of next.players)
        for (const c of p.hand)
            if (c.uid !== undefined && !seen.has(c.uid))
                f.newCards.add(c.uid);
    for (const c of next.loot)
        if (!seen.has(c.uid))
            f.newCards.add(c.uid);
    for (const p of next.players) {
        const old = prev?.players.find((q) => q.id === p.id);
        if (old && old.faith !== p.faith)
            f.faith.set(p.id, [old.faith, p.faith]);
        if (old && !old.locked_in && p.locked_in)
            f.locked.add(p.id);
    }
    if (prev?.project && next.project && prev.project.id === next.project.id) {
        for (const r of prev.project.requires)
            f.bars.set(r.tag, r.pledged);
    }
    else if (next.project) {
        for (const r of next.project.requires)
            f.bars.set(r.tag, 0);
    }
    for (const c of next.characters) {
        const was = prev?.characters.find((x) => x.slot === c.slot);
        if (c.owner && !was?.owner)
            f.claimed.add(c.slot);
    }
    if (prev) {
        for (const p of next.projects) {
            const was = prev.projects.find((q) => q.id === p.id);
            if (p.completed && was && !was.completed)
                toast(`${p.icon} The ${p.name} is complete!`, "celebrate");
        }
    }
    return f;
}
// --- Plumbing ------------------------------------------------------------------------------
function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}
function send(msg) {
    ws?.send(JSON.stringify({ v: 3, ...msg }));
}
function toast(message, kind = "") {
    toastEl.textContent = message;
    toastEl.className = `show ${kind}`;
    clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => { toastEl.className = kind; }, 3500);
}
const pidKey = (room) => `pid-${room}`;
function storage(key, value) {
    try {
        if (value !== undefined)
            localStorage.setItem(key, value);
        return localStorage.getItem(key);
    }
    catch {
        return null;
    }
}
// --- Joining and leaving -------------------------------------------------------------------
async function enterRoom(code) {
    roomId = code;
    history.replaceState(null, "", `?room=${encodeURIComponent(code)}`); // reloads rejoin
    let info;
    try {
        info = await (await fetch(`/api/rooms/${code}`)).json();
    }
    catch {
        return home("Could not reach the server.");
    }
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
function connect(playerId) {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    leaving = false;
    lostConnection = false;
    ws = new WebSocket(`${proto}://${location.host}/ws/${roomId}`);
    ws.onopen = () => send({ type: "join_game", name: myName, player_id: playerId });
    ws.onmessage = (ev) => {
        const m = JSON.parse(ev.data);
        if (m.type === "error")
            toast(m.message, "error");
        if (m.you) {
            you = m.you;
            sessionStorage.setItem(pidKey(roomId), m.you);
        }
        if (m.players)
            seats = m.players;
        if (m.seats)
            seats = m.seats;
        if (typeof m.difficulty === "number")
            difficulty = m.difficulty;
        fx = noFx();
        const seatIds = new Set(seats.map((p) => p.id));
        for (const id of seatIds)
            if (!prevSeatIds.has(id))
                fx.newSeats.add(id);
        prevSeatIds = seatIds;
        if (m.type === "game_state") {
            fx = { ...diff(view, m.view), newSeats: fx.newSeats };
            view = m.view;
            legal = m.legal_actions;
            if (view.phase !== "day")
                sacrificeChoice = null;
        }
        render();
    };
    ws.onclose = () => {
        ws = null;
        if (leaving)
            return;
        lostConnection = true;
        if (view || you)
            render();
        else
            home("Could not join that room.");
    };
}
/** Leave the room for good: the seat becomes free and this tab forgets it. */
function leave() {
    leaving = true;
    send({ type: "leave_game" });
    ws?.close();
    sessionStorage.removeItem(pidKey(roomId));
    ws = null;
    view = null;
    legal = [];
    seats = [];
    you = null;
    prevSeatIds = new Set();
    menuOpen = false;
    godOpen = null;
    sacrificeChoice = null;
    history.replaceState(null, "", location.pathname);
    home();
}
// --- Small building blocks -----------------------------------------------------------------
const KIND_ICON = { resource: "🪵", relic: "🏺", consumable: "🍯" };
const PHASES = {
    choose: "🃏 Choosing gods", night: "🌙 Night", day: "☀️ Day · gathering", evening: "🌅 Evening · preparation", game_over: "Game over",
};
const player = (id) => view?.players.find((p) => p.id === id);
const nameOf = (id) => player(id)?.name ?? "?";
const connected = (id) => seats.find((p) => p.id === id)?.connected ?? false;
/** Legal actions (with their index) matching a predicate. */
function acts(pred) {
    return legal.map((a, i) => [a, i]).filter(([a]) => pred(a));
}
function btn(i, label, opts = {}) {
    const confirm = opts.confirm ? ` data-confirm="${esc(opts.confirm)}"` : "";
    return `<button data-i="${i}" class="${opts.cls ?? ""}"${confirm}>${label}</button>`;
}
function picker(label, options, text, cls = "") {
    if (!options.length)
        return "";
    return `<select data-pick class="${cls}"><option value="">${esc(label)}</option>` +
        options.map(([a, i]) => `<option value="${i}">${esc(text(a))}</option>`).join("") + `</select>`;
}
/** Faith pips; pips that just changed are animated. */
function pips(faith, max, cls = "", change) {
    let html = "";
    for (let i = 0; i < max; i++) {
        let anim = "";
        if (change && change[1] > change[0] && i >= change[0] && i < change[1])
            anim = " gain";
        if (change && change[1] < change[0] && i >= change[1] && i < change[0])
            anim = " lose";
        html += `<i class="pip${i < faith ? " on" : ""}${anim}" style="--i:${i}"></i>`;
    }
    return `<span class="pips ${cls}" title="${faith} of ${max} faith">${html}</span>`;
}
const icon = (c) => c.icon || KIND_ICON[c.kind] || "";
const asset = (path) => `/assets/${encodeURI(path)}`;
/** The item's picture if it has one, otherwise its emoji icon. */
const art = (c, cls) => c.image ? `<img class="${cls}" src="${asset(c.image)}" alt="" loading="lazy">` : icon(c);
/** A god's face: their character portrait once chosen, otherwise their initial. */
function avatar(p) {
    if (p.mortal)
        return `<span class="avatar">💀</span>`;
    if (p.perk?.image)
        return `<img class="avatar" src="${asset(p.perk.image)}" alt="">`;
    return `<span class="avatar">${esc(p.name.slice(0, 1).toUpperCase())}</span>`;
}
function chip(c, extra = "") {
    if (c.hidden)
        return `<span class="chip hidden">❔ hidden ${esc(c.kind)}${extra}</span>`;
    return `<span class="chip ${esc(c.kind)}" data-card="${c.uid}">${art(c, "chip-img")} ${esc(c.name)}${extra}</span>`;
}
function kindLabel(c) {
    if (c.kind === "consumable")
        return `+${c.faith} faith`;
    return c.kind === "relic" ? "Relic" : "Resource";
}
let dealIndex = 0;
/** A portrait playing card. New cards are dealt in with a short stagger. */
function card(c, actions = "") {
    const isNew = c.uid !== undefined && fx.newCards.has(c.uid);
    const deal = isNew ? ` deal" style="--i:${dealIndex++}` : "";
    if (c.hidden) {
        return `<div class="card back${deal}"><div class="emblem">✦</div><small>hidden ${esc(c.kind)}</small></div>`;
    }
    return `<div class="card ${esc(c.kind)}${deal}" data-card="${c.uid}">
    <div class="ckind">${esc(kindLabel(c))}${c.private ? " · <span class='secret'>private</span>" : ""}</div>
    <div class="cicon">${art(c, "cimg")}</div>
    <div class="cname">${esc(c.name)}</div>
    ${c.flavor ? `<div class="flavor">${esc(c.flavor)}</div>` : ""}
    <div class="effect">${esc(c.effect)}</div>
    ${actions ? `<div class="cacts">${actions}</div>` : ""}
  </div>`;
}
function cost(reqs) {
    return `<div class="cost">${reqs.map((r) => `<span title="${esc(r.name)}">${esc(r.icon || r.name)}×${r.count}</span>`).join("")}</div>`;
}
// --- Screens -------------------------------------------------------------------------------
function render() {
    dealIndex = 0;
    document.body.dataset.phase = view ? (view.status === "in_progress" ? view.phase : "over") : "home";
    app.innerHTML = (lostConnection
        ? `<div class="banner warn">Connection lost. <button data-ui="reconnect" class="small">Reconnect</button></div>` : "") +
        (view ? gameScreen(view) : lobbyScreen());
    bind();
    // Progress bars start at their old width and grow to the new one.
    requestAnimationFrame(() => app.querySelectorAll("[data-w]").forEach((el) => { el.style.width = el.dataset.w; }));
    fx = noFx(); // local re-renders must not replay animations
}
function home(message = "") {
    document.body.dataset.phase = "home";
    const initial = new URLSearchParams(location.search).get("room") ?? "";
    myName = myName || storage("name") || "";
    app.innerHTML = `<div class="home enter">
    <h1 class="title">Divine</h1>
    <p class="tagline" id="tagline">${esc(tagline) || "&nbsp;"}</p>
    ${message ? `<p class="error">${esc(message)}</p>` : ""}
    <label>Your name<input id="name" maxlength="24" autocomplete="nickname" value="${esc(myName)}"></label>
    <button id="create" class="primary big">Create a game</button>
    <p class="or">or join one</p>
    <div class="row"><input id="room" placeholder="CODE" maxlength="4" autocapitalize="characters" value="${esc(initial)}"><button id="join" class="big">Join</button></div>
  </div>`;
    const readName = () => {
        myName = document.getElementById("name").value.trim() || "Player";
        storage("name", myName);
    };
    document.getElementById("create").onclick = async () => {
        readName();
        try {
            const r = await (await fetch("/api/rooms", { method: "POST" })).json();
            enterRoom(r.room_id);
        }
        catch {
            home("Could not reach the server.");
        }
    };
    document.getElementById("join").onclick = () => {
        readName();
        const code = document.getElementById("room").value.trim().toUpperCase();
        if (code)
            enterRoom(code);
    };
}
function seatPicker(free) {
    document.body.dataset.phase = "home";
    app.innerHTML = `<div class="home enter"><h2>Room ${esc(roomId)} is already playing</h2>` + (free.length
        ? `<p>Which god are you taking over?</p><div class="stack">` +
            free.map((p) => `<button class="big" data-seat="${esc(p.id)}">${esc(p.name)}</button>`).join("") + `</div>`
        : `<p>Every seat is taken right now.</p><button id="retry" class="big">Check again</button>`) +
        `<button id="back" class="link">Back</button></div>`;
    app.querySelectorAll("button[data-seat]").forEach((b) => b.addEventListener("click", () => connect(b.dataset.seat)));
    document.getElementById("retry")?.addEventListener("click", () => enterRoom(roomId));
    document.getElementById("back").addEventListener("click", () => home());
}
/** Names for the 0-10 difficulty scale (see docs/balance.md for the win rates). */
function difficultyName(d) {
    return d < 2 ? "Gentle" : d < 4 ? "Easy" : d < 6 ? "Normal" : d < 8 ? "Hard" : "Heroic";
}
function difficultyPanel() {
    const label = `<b>${esc(difficultyName(difficulty))}</b> <small class="muted">(${difficulty.toFixed(1)})</small>`;
    if (seats[0]?.id !== you)
        return `<p class="difficulty">Difficulty: ${label}</p>`;
    return `<label class="difficulty">Difficulty: ${label}
    <input id="difficulty" type="range" min="0" max="10" step="0.5" value="${difficulty}" aria-label="Difficulty">
    <small class="hint muted">Higher: bad nights come sooner and projects cost more. Adjusts to the number of gods.</small></label>`;
}
/** Where the others should go. "localhost" only works on the host's own machine. */
function joinHint() {
    const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
    let where = local ? "" : location.host;
    try {
        if (joinUrl)
            where = new URL(joinUrl).host;
    }
    catch { /* keep the page's address */ }
    return where
        ? `Others open <b>${esc(where)}</b> and join with this code.`
        : `Others open this computer's network address, port <b>${esc(location.port || "80")}</b>, and join with this code.`;
}
function lobbyScreen() {
    const meReady = seats.find((p) => p.id === you)?.ready;
    return `<div class="home lobby">
    <p class="muted">Room code</p><div class="code">${esc(roomId)}</div>
    <p class="muted">${joinHint()}</p>
    <ul class="seats">${seats.map((p) => `<li class="${fx.newSeats.has(p.id) ? "enter" : ""}"><span class="avatar">${esc(p.name.slice(0, 1).toUpperCase())}</span>${esc(p.name)}${p.id === you ? " <small>(you)</small>" : ""}<span class="ready">${p.ready ? "✔ ready" : "…"}</span></li>`).join("")}</ul>
    ${difficultyPanel()}
    ${meReady ? `<p class="muted waiting">Waiting for everyone to be ready</p>` : `<button id="ready" class="primary big">I'm ready</button>`}
    <button data-ui="leave" class="link">Leave</button>
  </div>`;
}
function gameScreen(v) {
    const me = player(v.you);
    if (v.status !== "in_progress")
        return gameOver(v);
    let main = "";
    if (me.mortal)
        main += `<div class="banner mortal">💀 You turned mortal. Watch, and hope the others restore you with relics.</div>`;
    if (v.phase === "choose")
        main += choosePanel(v);
    if (v.phase === "night")
        main += nightPanel(v, me);
    if (v.phase === "day")
        main += dayPanel(v, me);
    if (v.phase === "evening")
        main += eveningPanel(v, me);
    if (v.phase !== "evening" && me.hand.length) {
        main += `<h3>Your cards</h3><div class="cards">${me.hand.map((c) => card(c)).join("")}</div>`;
    }
    return topBar(v, me) + (menuOpen ? menu(v) : "") + campScene(v) +
        `<main class="${fx.phase ? "enter" : ""}">${main}</main>` + logPanel(v) + dock(v, me);
}
function topBar(v, me) {
    return `<header class="bar">
    <div><div class="day">Day ${v.day}<small> of ${v.days}</small></div><div class="phase">${PHASES[v.phase] ?? ""}</div></div>
    <div class="mine">${me.mortal ? `<span class="muted">mortal</span>` : pips(me.faith, v.max_faith, "", fx.faith.get(me.id))}<small>${esc(me.name)}${v.leader_id === me.id ? " ♛" : ""}</small></div>
    ${me.perk?.image ? `<img class="avatar me-avatar" src="${asset(me.perk.image)}" alt="">` : ""}
    <button data-ui="menu" class="icon" aria-label="Menu">☰</button>
  </header>`;
}
function menu(v) {
    const handover = picker("Make someone else leader…", acts((a) => a.type === "SetLeader"), (a) => nameOf(a.target));
    const end = acts((a) => a.type === "EndGame");
    return `<div class="menu enter">
    ${handover}
    ${end.length ? btn(end[0][1], "End the game for everyone", { cls: "danger", confirm: "End the game for everyone?" }) : ""}
    <button data-ui="leave" class="${end.length ? "" : "danger"}" data-confirm="Leave the game? Your seat becomes free for someone else.">Leave game</button>
    <button data-ui="menu" class="link">Close</button>
    ${v.leader_id === v.you ? "" : `<p class="muted">The leader is ${esc(nameOf(v.leader_id))}.</p>`}
    <p class="muted">Difficulty: ${esc(difficultyName(v.difficulty))} (${Number(v.difficulty).toFixed(1)})</p>
  </div>`;
}
function perkBlock(perk) {
    if (!perk)
        return "";
    return `<div class="perk">${perk.image ? `<img class="portrait" src="${asset(perk.image)}" alt="">` : ""}
    <div><b>${esc(perk.name)}</b>${perk.nickname ? ` <i>“${esc(perk.nickname)}”</i>` : ""}
    <div>${esc(perk.effect)}${perk.uses_left != null ? ` <b>${perk.uses_left ? `${perk.uses_left} left.` : "Used up."}</b>` : ""}</div>${perk.flavor ? `<small>“${esc(perk.flavor)}”</small>` : ""}</div></div>`;
}
/** Face-down character cards; flipping one makes that god yours. */
function choosePanel(v) {
    const mine = v.characters.find((c) => c.owner === v.you);
    const waiting = v.players.filter((p) => !v.characters.some((c) => c.owner === p.id)).map((p) => p.name);
    let html = mine
        ? `<section class="${fx.claimed.has(mine.slot) ? "reveal" : ""}" style="--i:5"><h2 class="center">You are the ${esc(mine.perk.name)}!</h2>
        <p class="muted center">The fall knocked most of your powers out of you. This one stuck.</p>${perkBlock(mine.perk)}</section>`
        : `<section class="center"><h2>Which god were you, again?</h2>
        <p class="muted">The fall left you a little confused. Flip a card to find out who you are.</p></section>`;
    html += `<div class="cards characters">` + v.characters.map((c) => {
        if (!c.owner) {
            const pick = acts((a) => a.type === "ChooseCharacter" && a.slot === c.slot);
            return pick.length
                ? `<button class="card back char-back" data-i="${pick[0][1]}" aria-label="Flip this card"><div class="emblem">✦</div></button>`
                : `<div class="card back char-back"><div class="emblem">✦</div></div>`;
        }
        const p = c.perk;
        const owner = c.owner === v.you ? "You" : nameOf(c.owner);
        return `<div class="char${fx.claimed.has(c.slot) ? " flipping" : ""}"><div class="inner">
      <div class="card character face${c.owner === v.you ? " mine" : ""}" title="${esc(p.effect)}">
        <div class="ckind">${esc(owner)}</div>
        ${p.image ? `<img class="cimg" src="${asset(p.image)}" alt="">` : ""}
        <div class="cname">${esc(p.name)}</div>
        ${p.nickname ? `<div class="nick">“${esc(p.nickname)}”</div>` : ""}
      </div>
      <div class="card back face rear"><div class="emblem">✦</div></div>
    </div></div>`;
    }).join("") + `</div>`;
    if (waiting.length)
        html += `<p class="muted center waiting">Waiting for ${esc(waiting.join(", "))}</p>`;
    else if (!acts((a) => a.type === "Begin").length)
        html += `<p class="muted center waiting">Waiting for ${esc(nameOf(v.leader_id))} to let night fall</p>`;
    return html;
}
/** Status line under a god: seat free, deciding / locked in (by day), or hand size. */
function godStatus(v, p) {
    if (!connected(p.id))
        return "💤 seat free";
    if (v.phase === "day" && !p.mortal)
        return p.locked_in ? "✔ locked in" : "… deciding";
    return `${p.hand.length} card${p.hand.length === 1 ? "" : "s"}`;
}
/** Details of the god whose chip or camp spot was tapped. */
function godInfo() {
    const g = godOpen ? player(godOpen) : undefined;
    if (!g)
        return "";
    return `<section class="godinfo enter"><b>${esc(g.name)}</b>${perkBlock(g.perk)}` +
        `<div class="chips">${g.hand.length ? g.hand.map((c) => chip(c)).join("") : `<span class="muted">No cards.</span>`}</div></section>`;
}
// --- Sprites ----------------------------------------------------------------------------
// Each god holds a random pose for a few seconds, then swaps; the figure hovers gently.
// Sprites are drawn at one shared scale relative to the camp picture, so their natural
// pixel heights are learned while preloading.
const spriteHeight = new Map();
const preloading = new Set();
function preloadSprites(paths) {
    for (const path of paths) {
        if (preloading.has(path))
            continue;
        preloading.add(path);
        const img = new Image();
        img.onload = () => {
            const first = !spriteHeight.has(path);
            spriteHeight.set(path, img.naturalHeight);
            if (first && view && app.querySelector(`img.sprite[data-poses*="${path}"]`))
                render();
        };
        img.src = asset(path);
    }
}
const POSE_MIN_MS = 2000;
const POSE_MAX_MS = 5000;
/** Each god's current pose and when it changes; kept across re-renders so updates don't reset it. */
const poseOf = new Map();
function holdPose(id, count, current = -1) {
    // A different pose than the current one, when there is a choice.
    const pose = count < 2 || current < 0 ? Math.floor(Math.random() * count)
        : (current + 1 + Math.floor(Math.random() * (count - 1))) % count;
    poseOf.set(id, { pose, until: Date.now() + POSE_MIN_MS + Math.random() * (POSE_MAX_MS - POSE_MIN_MS) });
    return pose;
}
window.setInterval(() => {
    if (reducedMotion || document.hidden)
        return;
    app.querySelectorAll("img.sprite[data-poses]").forEach((img) => {
        const poses = JSON.parse(img.dataset.poses);
        const id = img.dataset.god;
        const held = poseOf.get(id);
        if (poses.length < 2 || !held || Date.now() < held.until)
            return;
        img.src = asset(poses[holdPose(id, poses.length, held.pose)]);
    });
}, 250);
/** A god's figure in the camp: an animated sprite once they have a character with poses. */
function figure(p, seat) {
    const poses = p.perk?.sprites ?? [];
    if (!poses.length)
        return avatar(p);
    preloadSprites(poses);
    const held = poseOf.get(p.id);
    const pose = held && held.pose < poses.length ? held.pose : holdPose(p.id, poses.length);
    const h = spriteHeight.get(poses[0]);
    const size = h ? ` style="height:calc(${h} * var(--sprite-k))"` : "";
    return `<span class="figure" style="--d:${(-0.83 * seat) % 2.6}s">` +
        `<img class="sprite" src="${asset(poses[pose])}" data-god="${esc(p.id)}" data-poses="${esc(JSON.stringify(poses))}" alt=""${size}></span>` +
        `<span class="spot-shadow" style="--d:${(-0.83 * seat) % 2.6}s"></span>`;
}
/** Where seat `i` of `n` stands on the ring around the fire, in % of the camp picture.
 * Seats are spread evenly, starting on the left, so no two gods stand just above each
 * other. The theme's ring fits a full camp; fewer gods huddle closer. */
function ringSpot(camp, i, n) {
    const angle = Math.PI + (2 * Math.PI * i) / n;
    const k = Math.min(1, 0.55 + 0.06 * n);
    return [camp.fire[0] + k * camp.ring[0] * Math.cos(angle), camp.fire[1] + k * camp.ring[1] * Math.sin(angle)];
}
/** The camp picture with the gods gathered around the fire. */
function campScene(v) {
    const camp = v.scenario.camp;
    if (!camp)
        return godsStrip(v);
    const fire = `<div class="camp-fire" style="left:${camp.fire[0]}%;top:${camp.fire[1]}%"></div>`;
    const spots = v.players.map((p, i) => {
        const [x, y] = ringSpot(camp, i, v.players.length);
        const change = fx.faith.get(p.id);
        const badge = p.mortal ? "" : `<span class="faith-badge${change ? (change[1] > change[0] ? " gain" : " lose") : ""}">${p.faith}</span>`;
        const status = !connected(p.id) ? "💤" : v.phase === "day" && !p.mortal ? (p.locked_in ? "✔" : "…") : "";
        const sprite = (p.perk?.sprites ?? []).length > 0;
        const cls = ["spot", sprite && "has-sprite", p.mortal && "mortal", p.id === v.you && "me", godOpen === p.id && "open", !connected(p.id) && "away"].filter(Boolean).join(" ");
        return `<button class="${cls}" data-ui="god:${esc(p.id)}" style="left:${x.toFixed(2)}%;top:${y.toFixed(2)}%;--z:${Math.round(y * 10)}" aria-label="${esc(p.name)}: ${esc(godStatus(v, p))}">
      <span class="spot-body">${p.id === v.leader_id ? `<span class="crown">♛</span>` : ""}
      ${figure(p, i)}${badge}
      ${status ? `<span class="spot-status${fx.locked.has(p.id) ? " pop" : ""}">${status}</span>` : ""}</span>
      <span class="spot-name">${esc(p.name)}</span></button>`;
    }).join("");
    return `<div class="camp" style="background-image:url('${asset(camp.image)}')"><div class="camp-tint"></div>${fire}${spots}</div>` + godInfo();
}
function godsStrip(v) {
    return `<div class="gods">` + v.players.map((p) => {
        return `<button class="god${p.mortal ? " mortal" : ""}${p.id === v.you ? " me" : ""}${godOpen === p.id ? " open" : ""}" data-ui="god:${esc(p.id)}">
      ${avatar(p)}
      <span class="gname">${esc(p.name)}${p.id === v.leader_id ? " ♛" : ""}</span>
      ${p.mortal ? `<small>mortal</small>` : pips(p.faith, v.max_faith, "mini", fx.faith.get(p.id))}
      <small class="${fx.locked.has(p.id) ? "pop" : ""}">${godStatus(v, p)}</small></button>`;
    }).join("") + `</div>` + godInfo();
}
function nightPanel(v, me) {
    const e = v.last_event;
    let html = e ? `<div class="event-card${fx.phase ? " flip" : ""}">
      ${e.image ? `<img class="event-art" src="/assets/${encodeURI(e.image)}" alt="" width="176" height="176">` : ""}
      <div class="ecat">${esc(e.category.icon)} ${esc(e.category.name)} · Night ${v.day}</div>
      <h2>${esc(e.name)}</h2>
      ${e.flavor ? `<p class="flavor">“${esc(e.flavor)}”</p>` : ""}
      ${e.story ? `<p class="story">${esc(e.story)}</p>` : ""}
      <p class="effect">${esc(e.effect)}</p>
    </div>` : `<div class="event-card"><h2>A quiet night</h2></div>`;
    if (v.night_report.length) {
        html += `<ul class="report">${v.night_report.map((l, i) => `<li class="${fx.phase ? "reveal" : ""}" style="--i:${i + 3}">${esc(l)}</li>`).join("")}</ul>`;
    }
    if (v.day === 1 && me.perk)
        html += `<section class="${fx.phase ? "reveal" : ""}" style="--i:5"><h3>Your remaining divine power</h3>${perkBlock(me.perk)}</section>`;
    if (!acts((a) => a.type === "EndNight").length)
        html += `<p class="muted center waiting">Waiting for ${esc(nameOf(v.leader_id))} to end the night</p>`;
    return html;
}
function dayPanel(v, me) {
    const options = acts((a) => a.type === "Sacrifice");
    if (options.length) {
        return `<section><h2>How much faith will you sacrifice?</h2>
      <p class="muted">Each faith finds a card. Nobody sees the results until everyone has locked in.</p>
      <div class="tiles">${options.map(([a]) => {
            const all = a.amount === me.faith;
            return `<button class="tile${sacrificeChoice === a.amount ? " chosen" : ""}${all ? " risky" : ""}" data-ui="sac:${a.amount}">
          <b>${a.amount}</b><small>${a.amount === 0 ? "stay home" : all ? "all: you turn mortal" : `card${a.amount === 1 ? "" : "s"}`}</small></button>`;
        }).join("")}</div></section>`;
    }
    if (me.mortal)
        return "";
    const waiting = v.players.filter((p) => !p.mortal && !p.locked_in).map((p) => p.name);
    return `<section class="center locked"><div class="seal">${me.plan}</div><h2>${me.plan === 0 ? "Staying home" : "Locked in"}</h2>
    <p class="muted waiting">Waiting for ${esc(waiting.join(", "))}</p></section>`;
}
function eveningPanel(v, me) {
    let html = "";
    if (v.gatherings.length) {
        html += `<section><h3>Today's finds</h3><ul class="finds">` + v.gatherings.map((g, i) => {
            const who = `<b>${esc(nameOf(g.player_id))}</b>`;
            const cls = fx.phase ? "reveal" : "";
            if (g.fell)
                return `<li class="${cls}" style="--i:${i}">${who} sacrificed everything and turned mortal 💀</li>`;
            if (!g.sacrificed)
                return `<li class="${cls}" style="--i:${i}">${who} stayed home.</li>`;
            return `<li class="${cls}" style="--i:${i}">${who} <small>−${g.sacrificed} faith</small><div class="chips">${g.found.map((c) => chip(c)).join("") || `<span class="muted">found nothing</span>`}</div></li>`;
        }).join("") + `</ul></section>`;
    }
    if (!me.mortal) {
        html += `<h3>Your cards</h3>` + (me.hand.length ? `<div class="cards">` + me.hand.map((c) => {
            const own = (a) => a.card === c.uid;
            const actions = acts((a) => own(a) && a.type === "Consume").map(([, i]) => btn(i, `Eat +${c.faith}`, { cls: "small primary" })).join("") +
                acts((a) => own(a) && a.type === "Pledge").map(([, i]) => btn(i, "Pledge", { cls: "small primary" })).join("") +
                picker("Give to…", acts((a) => own(a) && a.type === "GiveCard"), (a) => nameOf(a.target), "small");
            return card(c, actions);
        }).join("") + `</div>` : `<p class="muted">You have no cards.</p>`);
    }
    html += projectPanel(v);
    if (v.loot.length) {
        html += `<h3>Loot <small class="muted">from fallen gods; gone at nightfall</small></h3><div class="cards">` + v.loot.map((c) => card(c, acts((a) => a.type === "TakeLoot" && a.card === c.uid).map(([, i]) => btn(i, "Take", { cls: "small primary" })).join(""))).join("") + `</div>`;
    }
    const mortals = v.players.filter((p) => p.mortal);
    if (mortals.length) {
        const apo = acts((a) => a.type === "Apotheosis");
        html += `<section><h3>Restore a mortal</h3>` + (apo.length
            ? apo.map(([a, i]) => btn(i, `✨ Restore ${esc(nameOf(a.target))}`, { cls: "primary", confirm: `Spend ${v.relics_per_apotheosis} relics to restore ${nameOf(a.target)}?` })).join("")
            : `<p class="muted">${esc(mortals.map((p) => p.name).join(", "))} can be restored by a god holding ${v.relics_per_apotheosis} relics. Pass relics to one god.</p>`) + `</section>`;
    }
    return html;
}
function projectPanel(v) {
    const p = v.project;
    let html = `<h3>Project</h3>`;
    if (p) {
        html += `<section class="project"><div class="phead"><span class="picon">${art(p, "picon-img")}</span><div><h2>${esc(p.name)}</h2><div class="effect">${esc(p.effect)}</div></div></div>` +
            p.requires.map((r) => {
                const from = Math.min(100, (100 * (fx.bars.get(r.tag) ?? r.pledged)) / r.count);
                const to = Math.min(100, (100 * r.pledged) / r.count);
                return `<div class="req"><span>${esc(r.icon)} ${esc(r.name)}</span><div class="bar-track"><div class="bar-fill" style="width:${from}%" data-w="${to}%"></div></div><span>${r.pledged}/${r.count}</span></div>`;
            }).join("") +
            (p.pledges.length ? `<div class="chips">` + p.pledges.map((pl) => {
                const back = acts((a) => a.type === "Unpledge" && a.card === pl.card.uid).map(([, i]) => btn(i, "↩", { cls: "tiny" })).join("");
                return chip(pl.card, ` <small>${esc(nameOf(pl.player_id))}</small>${back}`);
            }).join("") + `</div>` : `<p class="muted">Nothing pledged yet. Pledge matching cards from your hand.</p>`) +
            acts((a) => a.type === "AbandonProject").map(([, i]) => btn(i, "Abandon project", { cls: "small", confirm: "Abandon the project and return all pledges?" })).join("") +
            `</section>`;
    }
    else {
        const starts = acts((a) => a.type === "StartProject");
        const def = (id) => v.projects.find((x) => x.id === id);
        html += starts.length
            ? `<p class="muted">Pick tonight's project; everyone can chip in. Swipe for all ${starts.length} →</p><div class="cards scroll">` + starts.map(([a, i]) => {
                const d = def(a.project);
                return `<div class="card project-option">
          <div class="ckind">${d.single_use ? "Single use" : "Permanent"}</div>
          <div class="cicon">${art(d, "cimg") || "🏗️"}</div><div class="cname">${esc(d.name)}</div>
          ${cost(d.requires)}
          <div class="effect">${esc(d.effect)}</div>
          ${d.flavor ? `<div class="flavor">${esc(d.flavor)}</div>` : ""}
          <div class="cacts">${btn(i, "Start", { cls: "small primary" })}</div></div>`;
            }).join("") + `</div>`
            : `<p class="muted">No project under way. ${esc(nameOf(v.leader_id))} (the leader) can start one.</p>`;
    }
    const built = v.projects.filter((x) => x.completed);
    if (built.length) {
        html += `<div class="built">${built.map((x) => `<div><span>${art(x, "chip-img")}</span><b>${esc(x.name)}</b> <small>${esc(x.effect)}</small></div>`).join("")}</div>`;
    }
    return html;
}
function logPanel(v) {
    return `<details class="log"${logOpen ? " open" : ""}><summary>Log</summary><ol>` +
        v.log.slice(-25).reverse().map((l) => `<li>${esc(l)}</li>`).join("") + `</ol></details>`;
}
/** The phase's main button, pinned to the bottom of the screen. */
function dock(v, me) {
    let inner = "";
    const endNight = acts((a) => a.type === "EndNight");
    const endEvening = acts((a) => a.type === "EndEvening");
    const begin = acts((a) => a.type === "Begin");
    if (begin.length)
        inner = btn(begin[0][1], "🌙 Let night fall", { cls: "primary big" });
    else if (endNight.length)
        inner = btn(endNight[0][1], "☀️ End night", { cls: "primary big" });
    else if (v.phase === "day" && sacrificeChoice !== null) {
        const i = legal.findIndex((a) => a.type === "Sacrifice" && a.amount === sacrificeChoice);
        if (i >= 0) {
            const all = sacrificeChoice === me.faith;
            inner = btn(i, sacrificeChoice === 0 ? "Lock in: stay home" : `Lock in: sacrifice ${sacrificeChoice}`, {
                cls: `primary big${all ? " danger" : ""}`,
                confirm: all ? "That is all your faith: you turn mortal before finding anything. Really?" : undefined,
            });
        }
    }
    else if (endEvening.length) {
        inner = btn(endEvening[0][1], "🌙 End evening", {
            cls: "primary big",
            confirm: v.project ? "The unfinished project will be abandoned and pledges returned. End the evening?" : "End the evening and let night fall?",
        });
    }
    return inner ? `<div class="dock${fx.phase ? " enter" : ""}">${inner}</div>` : "";
}
function gameOver(v) {
    const s = v.scenario;
    const [title, text] = v.status === "won"
        ? ["Welcome back to the Pantheon!", s.victory || `The gods survived ${v.days} days on earth.`]
        : v.status === "lost" ? ["The pantheon is no more", s.defeat || `Every god turned mortal on day ${v.day}.`]
            : ["Game ended", `The leader ended the game on day ${v.day}.`];
    return `<div class="home over enter"><div class="big-icon">${v.status === "won" ? "🏛️" : v.status === "lost" ? "💀" : "🛑"}</div>
    <h1>${esc(title)}</h1><p>${esc(text)}</p>
    <button data-ui="home" class="primary big">Back to main screen</button></div>` + logPanel(v);
}
// --- Events --------------------------------------------------------------------------------
/** How a card leaves when acted on, before the server's new state replaces it. */
const LEAVE = {
    Consume: "eaten", GiveCard: "given", Pledge: "pledged", TakeLoot: "taken", Unpledge: "taken",
};
function act(index, from) {
    menuOpen = false;
    const action = legal[index];
    const cardEl = from.closest(".card, .chip");
    const leaveCls = LEAVE[action.type];
    if (action.type === "ChooseCharacter") {
        from.classList.add("picking");
        send({ type: "player_action", action });
    }
    else if (leaveCls && cardEl && !reducedMotion) {
        cardEl.classList.add(leaveCls);
        window.setTimeout(() => send({ type: "player_action", action }), 280);
    }
    else {
        send({ type: "player_action", action });
    }
}
function bind() {
    document.getElementById("ready")?.addEventListener("click", () => send({ type: "ready" }));
    const slider = document.getElementById("difficulty");
    slider?.addEventListener("input", () => {
        const b = slider.parentElement?.querySelector("b");
        if (b)
            b.textContent = difficultyName(Number(slider.value));
    });
    slider?.addEventListener("change", () => send({ type: "set_difficulty", difficulty: Number(slider.value) }));
    app.querySelectorAll("button[data-i]").forEach((b) => b.addEventListener("click", () => {
        if (b.dataset.confirm && !window.confirm(b.dataset.confirm))
            return;
        act(Number(b.dataset.i), b);
    }));
    app.querySelectorAll("select[data-pick]").forEach((s) => s.addEventListener("change", () => { if (s.value)
        act(Number(s.value), s); }));
    app.querySelectorAll("[data-ui]").forEach((el) => el.addEventListener("click", () => {
        const ui = el.dataset.ui;
        if (el.dataset.confirm && !window.confirm(el.dataset.confirm))
            return;
        if (ui === "menu")
            menuOpen = !menuOpen;
        else if (ui === "leave" || ui === "home")
            return leave();
        else if (ui === "reconnect") {
            lostConnection = false;
            view = null;
            return void enterRoom(roomId);
        }
        else if (ui.startsWith("god:"))
            godOpen = godOpen === ui.slice(4) ? null : ui.slice(4);
        else if (ui.startsWith("sac:"))
            sacrificeChoice = Number(ui.slice(4));
        render();
    }));
    app.querySelector("details.log")?.addEventListener("toggle", (e) => {
        logOpen = e.target.open;
    });
}
/** The running theme's tagline and menu backdrop (the camp, behind home, lobby, game over). */
let tagline = "";
let joinUrl = null; // the address phones should open, if the server knows it
fetch("/api/scenario").then((r) => r.json()).then((s) => {
    tagline = s.tagline;
    joinUrl = s.url ?? null;
    const el = document.getElementById("tagline");
    if (el)
        el.textContent = tagline;
    if (s.backdrop)
        document.body.style.setProperty("--backdrop", `url("${asset(s.backdrop)}")`);
}).catch(() => undefined);
const initialRoom = new URLSearchParams(location.search).get("room");
if (initialRoom && sessionStorage.getItem(pidKey(initialRoom.toUpperCase()))) {
    myName = storage("name") ?? "";
    enterRoom(initialRoom.toUpperCase()); // a reload rejoins automatically
}
else {
    home();
}
