// How the client reaches the hub. Every transport carries the same protocol messages:
// a WebSocket to the Python server, a WebRTC data channel to the host phone, or (on the
// host phone itself) a direct call into the in-browser hub.
/** Bump together with PROTOCOL_VERSION in src/divine/server/protocol.py. */
export const PROTOCOL_VERSION = 4;
class Base {
    constructor() {
        this.onmessage = null;
        this.onclose = null;
        this.closed = false;
    }
    gone() {
        if (this.closed)
            return;
        this.closed = true;
        this.onclose?.();
    }
}
export class WsTransport extends Base {
    constructor(roomId) {
        super();
        this.queue = [];
        const url = new URL(`ws/${encodeURIComponent(roomId)}`, document.baseURI);
        url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
        this.ws = new WebSocket(url);
        this.ws.onopen = () => { for (const m of this.queue.splice(0))
            this.ws.send(m); };
        this.ws.onmessage = (ev) => this.onmessage?.(JSON.parse(ev.data));
        this.ws.onclose = () => this.gone();
    }
    send(msg) {
        const text = JSON.stringify({ v: PROTOCOL_VERSION, ...msg });
        if (this.ws.readyState === WebSocket.OPEN)
            this.ws.send(text);
        else if (this.ws.readyState === WebSocket.CONNECTING)
            this.queue.push(text);
    }
    close() { this.ws.close(); }
}
// --- WebRTC data channels ---------------------------------------------------------------
// Messages are split into chunks, so a long game's state never exceeds what a browser's
// data channel accepts in one message. Each chunk starts with "+" (more follow) or ".".
const CHUNK = 16000;
export function channelSend(channel, text) {
    if (channel.readyState !== "open")
        return;
    for (let i = 0; i < text.length; i += CHUNK) {
        const last = i + CHUNK >= text.length;
        channel.send((last ? "." : "+") + text.slice(i, i + CHUNK));
    }
}
/** Reassembles chunked messages from a channel and hands over each complete one. */
export function channelReceiver(onText) {
    let buffer = "";
    return (ev) => {
        const data = String(ev.data);
        buffer += data.slice(1);
        if (data[0] === ".") {
            const text = buffer;
            buffer = "";
            onText(text);
        }
    };
}
/** Calls `onGone` once when the peer is unreachable: channel closed, or the connection
 * failed, or it stayed interrupted for 10 seconds. */
export function watchPeer(pc, channel, onGone) {
    let done = false;
    let timer = 0;
    const gone = () => {
        if (done)
            return;
        done = true;
        clearTimeout(timer);
        channel.close();
        pc.close();
        onGone();
    };
    channel.addEventListener("close", gone);
    pc.addEventListener("connectionstatechange", () => {
        const s = pc.connectionState;
        if (s === "failed" || s === "closed")
            gone();
        else if (s === "disconnected") {
            clearTimeout(timer);
            timer = window.setTimeout(gone, 10000);
        }
        else if (s === "connected")
            clearTimeout(timer);
    });
}
/** A joining phone's connection to the host phone. */
export class PeerTransport extends Base {
    constructor(pc, channel) {
        super();
        this.pc = pc;
        this.channel = channel;
        channel.onmessage = channelReceiver((text) => this.onmessage?.(JSON.parse(text)));
        watchPeer(pc, channel, () => this.gone());
    }
    send(msg) { channelSend(this.channel, JSON.stringify({ v: PROTOCOL_VERSION, ...msg })); }
    close() {
        this.channel.close();
        this.pc.close();
        this.gone();
    }
}
/** The host player's own connection: no network, same messages. */
export class LocalTransport extends Base {
    constructor(hub) {
        super();
        // Deliver asynchronously, like a real network, so a reply never arrives mid-render.
        this.link = hub.openLocal((msg) => queueMicrotask(() => { if (!this.closed)
            this.onmessage?.(msg); }), () => queueMicrotask(() => this.gone()));
    }
    send(msg) { if (!this.closed)
        this.link.send({ v: PROTOCOL_VERSION, ...msg }); }
    close() {
        if (this.closed)
            return;
        this.link.close();
        this.gone();
    }
}
