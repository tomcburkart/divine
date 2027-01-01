// Pairing phones without any server: the host shows an invite (a WebRTC offer) as a QR
// code, the joining phone scans it and shows its answer, and the host scans that. After
// that the two phones talk directly over the local network. No STUN or TURN: players are in
// the same room, on the same Wi-Fi.

import { decodeCode, encodeCode } from "./codec.js";

const RTC_CONFIG: RTCConfiguration = { iceServers: [] };
const GATHER_MS = 3000;
export const CONNECT_MS = 15000;

/** Resolves when the connection knows all its addresses (or after a short wait). */
function gathered(pc: RTCPeerConnection): Promise<void> {
  return new Promise((resolve) => {
    if (pc.iceGatheringState === "complete") return resolve();
    const timer = window.setTimeout(resolve, GATHER_MS);
    pc.addEventListener("icegatheringstatechange", () => {
      if (pc.iceGatheringState === "complete") { clearTimeout(timer); resolve(); }
    });
  });
}

function opened(channel: RTCDataChannel, ms: number): Promise<RTCDataChannel> {
  return new Promise((resolve, reject) => {
    if (channel.readyState === "open") return resolve(channel);
    const timer = window.setTimeout(() => reject(new Error(
      "The phones couldn't reach each other. Are both on the same Wi-Fi? Some guest networks keep phones apart.")), ms);
    channel.addEventListener("open", () => { clearTimeout(timer); resolve(channel); });
  });
}

export interface Peer { pc: RTCPeerConnection; channel: RTCDataChannel }

/** The host side of one pairing: an invite waiting for its answer. */
export class Invite {
  private constructor(readonly code: string, private peer: Peer) {}

  static async create(): Promise<Invite> {
    const pc = new RTCPeerConnection(RTC_CONFIG);
    const channel = pc.createDataChannel("divine", { ordered: true });
    await pc.setLocalDescription(await pc.createOffer());
    await gathered(pc);
    return new Invite(await encodeCode("invite", pc.localDescription!.sdp), { pc, channel });
  }

  /** Takes the joining phone's answer; resolves once the two phones are connected. */
  async accept(answer: string): Promise<Peer> {
    const sdp = await decodeCode(answer, "answer");
    await this.peer.pc.setRemoteDescription({ type: "answer", sdp });
    try {
      await opened(this.peer.channel, CONNECT_MS);
    } catch (err) {
      this.discard();
      throw err;
    }
    return this.peer;
  }

  discard(): void { this.peer.pc.close(); }
}

/** The joining side: answer the host's invite. `connected` resolves when the host has
 * scanned the answer and the channel is open. */
export async function answerInvite(invite: string): Promise<{ code: string; connected: Promise<Peer>; cancel: () => void }> {
  const sdp = await decodeCode(invite, "invite");
  const pc = new RTCPeerConnection(RTC_CONFIG);
  const channel = new Promise<RTCDataChannel>((resolve) => {
    pc.ondatachannel = (ev) => resolve(ev.channel);
  });
  await pc.setRemoteDescription({ type: "offer", sdp });
  await pc.setLocalDescription(await pc.createAnswer());
  await gathered(pc);
  const code = await encodeCode("answer", pc.localDescription!.sdp);
  // No timeout here: we can't tell when the host gets round to scanning.
  const connected = channel.then((ch) => opened(ch, 24 * 3600 * 1000)).then((ch) => ({ pc, channel: ch }));
  return { code, connected, cancel: () => pc.close() };
}

// --- QR codes ------------------------------------------------------------------------------
// The libraries are only loaded in static mode, when the first code is shown or scanned.

declare const jsQR: (data: Uint8ClampedArray, w: number, h: number, opts?: object) => { data: string } | null;
let qrLib: Promise<any> | null = null;
let scanLib: Promise<void> | null = null;

const vendor = (file: string) => new URL(`static/vendor/${file}`, document.baseURI).href;

/** An SVG QR code for `text`. */
export async function qrSvg(text: string): Promise<string> {
  qrLib ??= import(vendor("qrcode.mjs")).then((m) => m.default);
  const qrcode = await qrLib;
  const qr = qrcode(0, "L");
  qr.addData(text, "Byte");
  qr.make();
  return qr.createSvgTag({ cellSize: 4, margin: 4, scalable: true });
}

function loadScanner(): Promise<void> {
  scanLib ??= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = vendor("jsQR.js");
    s.onload = () => resolve();
    s.onerror = () => { scanLib = null; reject(new Error("Could not load the code scanner.")); };
    document.head.appendChild(s);
  });
  return scanLib;
}

/** A full-screen camera overlay that resolves with the first QR code read, or with text
 * pasted into its box. Resolves null when cancelled. It lives outside #app, so the game's
 * re-renders don't disturb it. */
export function scan(title: string): Promise<string | null> {
  return new Promise((resolve) => {
    const el = document.createElement("div");
    el.id = "scanner";
    el.innerHTML = `<div class="scan-box">
      <h2>${title}</h2>
      <div class="scan-view"><video playsinline muted></video><p class="muted scan-note">Starting the camera…</p></div>
      <label class="muted">No camera? Paste the code instead
        <span class="row"><input class="scan-paste" autocomplete="off" spellcheck="false" placeholder="DV1.…"><button class="scan-use">Use</button></span></label>
      <button class="link scan-cancel">Cancel</button></div>`;
    document.body.appendChild(el);
    const video = el.querySelector("video")!;
    const note = el.querySelector<HTMLElement>(".scan-note")!;
    let stream: MediaStream | null = null;
    let timer = 0;
    let finished = false;
    const finish = (value: string | null) => {
      if (finished) return;
      finished = true;
      clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
      el.remove();
      resolve(value);
    };
    el.querySelector<HTMLButtonElement>(".scan-cancel")!.onclick = () => finish(null);
    const paste = el.querySelector<HTMLInputElement>(".scan-paste")!;
    el.querySelector<HTMLButtonElement>(".scan-use")!.onclick = () => { if (paste.value.trim()) finish(paste.value.trim()); };

    (async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        note.textContent = "This browser can't use the camera here; paste the code instead.";
        return;
      }
      try {
        await loadScanner();
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      } catch {
        note.textContent = "No camera access. Allow it in the browser settings, or paste the code.";
        return;
      }
      if (finished) { stream.getTracks().forEach((t) => t.stop()); return; }
      video.srcObject = stream;
      await video.play().catch(() => undefined);
      note.textContent = "Point the camera at the code.";
      const canvas = document.createElement("canvas");
      const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
      timer = window.setInterval(() => {
        if (!video.videoWidth) return;
        const scale = Math.min(1, 640 / video.videoWidth);
        canvas.width = Math.round(video.videoWidth * scale);
        canvas.height = Math.round(video.videoHeight * scale);
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const hit = jsQR(img.data, img.width, img.height, { inversionAttempts: "dontInvert" });
        if (hit?.data.startsWith("DV1.")) finish(hit.data);
      }, 125);
    })();
  });
}
