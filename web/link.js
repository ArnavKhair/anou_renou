// Shared by the TV and by Renou's buttons: the stream from Python, and the keys that stand in for buttons.
"use strict";
const $ = id => document.getElementById(id), root = document.body;
const send = (kind, what) => fetch(`${kind}/${encodeURIComponent(what)}`, { method: "POST" }).catch(() => {});
const make = (tag, className, text) => { const e = document.createElement(tag); if (className) e.className = className; if (text != null) e.textContent = text; return e; };

// The same marks are on Renou's buttons and on the TV, so one can be matched to the other at a glance
const MARKS = { space: "M4 4.5v15L13.5 12zM15 5h2.6v14H15zM19.6 5h2.6v14h-2.6z", skip: "M5 4.5v15L16 12zM17 5h3v14h-3z", more: "M10.4 4h3.2v6.4H20v3.2h-6.4V20h-3.2v-6.4H4v-3.2h6.4z", end: "M5.5 5.5h13v13h-13z",
  // on the TV the big button shows what it does right now
  pause: "M6.5 4.5h4v15h-4zM13.5 4.5h4v15h-4z", play: "M7 4v16L20 12z" };
function mark(key) {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), path = document.createElementNS(ns, "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); path.setAttribute("d", MARKS[key]); svg.append(path);
  return svg;
}

const KEYS = { " ": "space", s: "skip", b: "foot", h: "helped", m: "more", Escape: "end", q: "quit" };
addEventListener("keydown", e => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
  if (e.key === "f") { document.fullscreenElement ? document.exitFullscreen() : ($("tv") || document.documentElement).requestFullscreen(); return; }
  if (!KEYS[e.key]) return;
  e.preventDefault();
  send("key", KEYS[e.key]);
});

// The stream: [state length][picture length][state][picture], over and over. `on(null)` = Renou has stopped
async function read(path, on) {
  const reader = (await fetch(path)).body.getReader(), text = new TextDecoder();
  let buf = new Uint8Array(0);
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    const next = new Uint8Array(buf.length + value.length); next.set(buf); next.set(value, buf.length); buf = next;
    let packet = null, at = 0;
    while (buf.length - at >= 8) {                  // keep only the newest complete one
      const v = new DataView(buf.buffer, buf.byteOffset + at), a = v.getUint32(0, true), b = v.getUint32(4, true);
      if (buf.length - at < 8 + a + b) break;
      packet = [at + 8, a, b]; at += 8 + a + b;
    }
    if (!packet) continue;
    const [p, a, b] = packet, s = JSON.parse(text.decode(buf.subarray(p, p + a)));
    const bitmap = b ? await createImageBitmap(new Blob([buf.slice(p + a, p + a + b)], { type: "image/jpeg" })) : null;
    buf = buf.slice(at);
    on(s, bitmap);
  }
}
async function listen(path, on) {
  for (;;) { try { await read(path, on); } catch (e) { console.error(e); } on(null); await new Promise(r => setTimeout(r, 700)); }
}
