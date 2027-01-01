// Pairing codes: a WebRTC session description packed small enough for a QR code.
// `DV1.o.<data>` is the host's invite (an offer), `DV1.a.<data>` a joining phone's answer;
// <data> is the SDP, deflated and base64url-encoded. No DOM here, so Node can test it.
const TAG = { invite: "o", answer: "a" };
const PATTERN = /^DV1\.([oa])\.([A-Za-z0-9_-]+)$/;
async function pipe(bytes, stream) {
    const out = new Blob([bytes]).stream().pipeThrough(stream);
    return new Uint8Array(await new Response(out).arrayBuffer());
}
function toBase64Url(bytes) {
    let bin = "";
    for (const b of bytes)
        bin += String.fromCharCode(b);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function fromBase64Url(text) {
    const bin = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
    return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}
export async function encodeCode(kind, sdp) {
    const packed = await pipe(new TextEncoder().encode(sdp), new CompressionStream("deflate-raw"));
    return `DV1.${TAG[kind]}.${toBase64Url(packed)}`;
}
/** The SDP inside a code, or an error with a message fit to show the player. */
export async function decodeCode(text, expected) {
    const m = PATTERN.exec(text.trim());
    if (!m)
        throw new Error("That doesn't look like a Divine code.");
    if (m[1] !== TAG[expected]) {
        throw new Error(expected === "invite"
            ? "That's another player's answer. Scan the code on the host's phone."
            : "That's an invite. Scan the code on the phone that wants to join.");
    }
    try {
        return new TextDecoder().decode(await pipe(fromBase64Url(m[2]), new DecompressionStream("deflate-raw")));
    }
    catch {
        throw new Error("That code is damaged. Try scanning it again.");
    }
}
