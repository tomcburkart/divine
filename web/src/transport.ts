// How the client reaches the hub. Every transport carries the same protocol messages:
// a WebSocket to the Python server, a WebRTC data channel to the host phone, or (on the
// host phone itself) a direct call into the in-browser hub.

export type Json = Record<string, any>;

/** Bump together with PROTOCOL_VERSION in src/divine/server/protocol.py. */
export const PROTOCOL_VERSION = 4;

export interface Transport {
  send(msg: Json): void;
  close(): void;
  onmessage: ((msg: Json) => void) | null;
  /** Called once when the connection is gone, whoever closed it. */
  onclose: (() => void) | null;
}

abstract class Base implements Transport {
  onmessage: ((msg: Json) => void) | null = null;
  onclose: (() => void) | null = null;
  protected closed = false;
  abstract send(msg: Json): void;
  abstract close(): void;
  protected gone(): void {
    if (this.closed) return;
    this.closed = true;
    this.onclose?.();
  }
}

export class WsTransport extends Base {
  private ws: WebSocket;
  private queue: string[] = [];

  constructor(roomId: string) {
    super();
    const url = new URL(`ws/${encodeURIComponent(roomId)}`, document.baseURI);
    url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
    this.ws = new WebSocket(url);
    this.ws.onopen = () => { for (const m of this.queue.splice(0)) this.ws.send(m); };
    this.ws.onmessage = (ev) => this.onmessage?.(JSON.parse(ev.data));
    this.ws.onclose = () => this.gone();
  }

  send(msg: Json): void {
    const text = JSON.stringify({ v: PROTOCOL_VERSION, ...msg });
    if (this.ws.readyState === WebSocket.OPEN) this.ws.send(text);
    else if (this.ws.readyState === WebSocket.CONNECTING) this.queue.push(text);
  }

  close(): void { this.ws.close(); }
}

// --- WebRTC data channels ---------------------------------------------------------------
// Messages are split into chunks, so a long game's state never exceeds what a browser's
// data channel accepts in one message. Each chunk starts with "+" (more follow) or ".".

const CHUNK = 16000;

export function channelSend(channel: RTCDataChannel, text: string): void {
  if (channel.readyState !== "open") return;
  for (let i = 0; i < text.length; i += CHUNK) {
    const last = i + CHUNK >= text.length;
    channel.send((last ? "." : "+") + text.slice(i, i + CHUNK));
  }
}

/** Reassembles chunked messages from a channel and hands over each complete one. */
export function channelReceiver(onText: (text: string) => void): (ev: MessageEvent) => void {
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
export function watchPeer(pc: RTCPeerConnection, channel: RTCDataChannel, onGone: () => void): void {
  let done = false;
  let timer = 0;
  const gone = () => {
    if (done) return;
    done = true;
    clearTimeout(timer);
    channel.close();
    pc.close();
    onGone();
  };
  channel.addEventListener("close", gone);
  pc.addEventListener("connectionstatechange", () => {
    const s = pc.connectionState;
    if (s === "failed" || s === "closed") gone();
    else if (s === "disconnected") { clearTimeout(timer); timer = window.setTimeout(gone, 10000); }
    else if (s === "connected") clearTimeout(timer);
  });
}

/** A joining phone's connection to the host phone. */
export class PeerTransport extends Base {
  constructor(private pc: RTCPeerConnection, private channel: RTCDataChannel) {
    super();
    channel.onmessage = channelReceiver((text) => this.onmessage?.(JSON.parse(text)));
    watchPeer(pc, channel, () => this.gone());
  }

  send(msg: Json): void { channelSend(this.channel, JSON.stringify({ v: PROTOCOL_VERSION, ...msg })); }

  close(): void {
    this.channel.close();
    this.pc.close();
    this.gone();
  }
}

/** What the host phone's own screen needs from the in-browser hub (see host.ts). */
export interface LocalHub {
  openLocal(deliver: (msg: Json) => void, closed: () => void): { send(msg: Json): void; close(): void };
}

/** The host player's own connection: no network, same messages. */
export class LocalTransport extends Base {
  private link: { send(msg: Json): void; close(): void };

  constructor(hub: LocalHub) {
    super();
    // Deliver asynchronously, like a real network, so a reply never arrives mid-render.
    this.link = hub.openLocal(
      (msg) => queueMicrotask(() => { if (!this.closed) this.onmessage?.(msg); }),
      () => queueMicrotask(() => this.gone()),
    );
  }

  send(msg: Json): void { if (!this.closed) this.link.send({ v: PROTOCOL_VERSION, ...msg }); }

  close(): void {
    if (this.closed) return;
    this.link.close();
    this.gone();
  }
}
