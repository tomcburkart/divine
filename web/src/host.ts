// Static mode's host phone: runs the Python hub (src/divine/server/browser_host.py) under
// Pyodide and routes its messages to the other phones' data channels and to this phone's own
// screen. No game rules here: every message goes through the same Python code as on the
// server.

import { Invite, Peer, qrSvg } from "./pairing.js";
import { channelReceiver, channelSend, Json, LocalHub, watchPeer } from "./transport.js";

const SAVE_KEY = "divine-host";
const LOCAL = "host";

/** The last hosted game, saved after every change so a reload can resume it. */
export interface Saved { snapshot: string; me: string | null }

export function savedGame(): Saved | null {
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

export function forgetSavedGame(): void {
  try { localStorage.removeItem(SAVE_KEY); } catch { /* private mode */ }
}

interface Sink { send(msg: Json): void; close(): void }

/** The Python object, as far as this file uses it. Every argument and result is a string. */
interface BrowserHost {
  create_room(): string;
  open(conn: string): string;
  receive(conn: string, text: string): string;
  close(conn: string): string;
  snapshot(): string;
  restore(snapshot: string): string;
  resume(): string;
}

export class Host implements LocalHub {
  roomId = "";
  /** This phone's own player id, kept with the save. */
  me: string | null = null;
  /** The invite on show, as an SVG QR code, with its text for copying. */
  invite: { code: string; svg: string } | null = null;
  /** Called when the invite changes, so the page can re-render. */
  onchange: () => void = () => undefined;
  private current: Invite | null = null;
  private sinks = new Map<string, Sink>();
  private next = 1;
  private stopped = false;

  private constructor(private py: BrowserHost) {}

  static async start(scenarioId: string, progress: (text: string) => void): Promise<Host> {
    progress("Waking the gods (loading Python)…");
    const base = document.baseURI;
    const { loadPyodide } = await import(new URL("pyodide/pyodide.mjs", base).href);
    const pyodide = await loadPyodide({ indexURL: new URL("pyodide/", base).href });
    progress("Unpacking the Pantheon…");
    const zip = await (await fetch(new URL("divine.zip", base))).arrayBuffer();
    pyodide.unpackArchive(zip, "zip", { extractDir: "/home/pyodide/divine-app" });
    pyodide.runPython("import sys; sys.path.insert(0, '/home/pyodide/divine-app')");
    const mod = pyodide.pyimport("divine.server.browser_host");
    return new Host(mod.BrowserHost(scenarioId));
  }

  create(): string {
    this.roomId = this.py.create_room();
    this.save();
    return this.roomId;
  }

  /** Bring a saved game back. It stays paused until `resume`. */
  restore(saved: Saved): string {
    this.roomId = this.py.restore(saved.snapshot);
    this.me = saved.me;
    return this.roomId;
  }

  resume(): void { this.run(this.py.resume()); }

  openLocal(deliver: (msg: Json) => void, closed: () => void): Sink {
    this.sinks.set(LOCAL, { send: deliver, close: closed });
    this.run(this.py.open(LOCAL));
    return {
      send: (msg) => this.run(this.py.receive(LOCAL, JSON.stringify(msg))),
      close: () => { if (this.sinks.delete(LOCAL)) this.run(this.py.close(LOCAL)); },
    };
  }

  /** A phone finished pairing: from now on it talks to the hub like any connection. */
  private addPeer({ pc, channel }: Peer): void {
    const conn = `phone-${this.next++}`;
    this.sinks.set(conn, {
      send: (msg) => channelSend(channel, JSON.stringify(msg)),
      close: () => { channel.close(); pc.close(); },
    });
    channel.onmessage = channelReceiver((text) => this.run(this.py.receive(conn, text)));
    watchPeer(pc, channel, () => { if (this.sinks.delete(conn)) this.run(this.py.close(conn)); });
    this.run(this.py.open(conn));
  }

  // --- Pairing -----------------------------------------------------------------------

  /** Prepare the next invite. One invite pairs one phone. */
  async newInvite(): Promise<void> {
    this.current?.discard();
    this.current = null;
    this.invite = null;
    const invite = await Invite.create();
    if (this.stopped) return invite.discard();
    const svg = await qrSvg(invite.code);
    this.current = invite;
    this.invite = { code: invite.code, svg };
    this.onchange();
  }

  /** The host scanned a joining phone's answer. Rejects with a message fit for the player. */
  async acceptAnswer(answer: string): Promise<void> {
    const invite = this.current;
    if (!invite) throw new Error("The invite isn't ready yet. Try again in a moment.");
    this.current = null;
    this.invite = null;
    const next = this.newInvite();  // the next phone can start scanning right away
    try {
      this.addPeer(await invite.accept(answer));
    } finally {
      await next.catch(() => undefined);
    }
  }

  // --- Plumbing ----------------------------------------------------------------------

  /** Carry out the hub's replies, then save the game. */
  private run(outputs: string): void {
    for (const out of JSON.parse(outputs) as Json[]) {
      const sink = this.sinks.get(out.to);
      if (!sink) continue;
      if (out.close) {
        this.sinks.delete(out.to);
        sink.close();
      } else {
        if (out.to === LOCAL && out.msg.you) this.me = out.msg.you;
        sink.send(out.msg);
      }
    }
    this.save();
  }

  private save(): void {
    if (this.stopped || !this.roomId) return;
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify({ snapshot: this.py.snapshot(), me: this.me }));
    } catch { /* storage full or disabled: the game goes on, it just can't be resumed */ }
  }

  /** End hosting: every phone is disconnected and the save is forgotten. */
  stop(): void {
    this.stopped = true;
    this.current?.discard();
    this.current = null;
    this.invite = null;
    for (const [conn, sink] of [...this.sinks]) if (conn !== LOCAL) sink.close();
    this.sinks.clear();
    forgetSavedGame();
  }
}
