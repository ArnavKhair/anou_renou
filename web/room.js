// The room around the TV: Renou and its physical buttons. It hears from Python the same way the TV does, but
// never gets the camera picture.
"use strict";
const alone = location.hash === "#buttons";          // a real TV is connected: just the device here
root.classList.toggle("no-tv", alone);
if (!alone) $("tv").src = "./";

const caps = Object.fromEntries([...document.querySelectorAll("button[data-key]")].map(b => [b.dataset.key, b]));
for (const [key, cap] of Object.entries(caps)) {
  cap.append(mark(key));
  cap.onclick = () => { cap.blur(); send("key", key); };
}
// Which session it is. The next one begins only when it's clicked here: there's no key for it, and opening the app doesn't count
const plan = $("plan"), next = plan.querySelector("button");
next.onclick = () => { next.blur(); send("key", "next"); };
// Only in test mode: `tape.js` and tape.py do the work
const [take, folder] = $("test").querySelectorAll("button");
take.onclick = () => { take.blur(); send("key", "tape"); };
folder.onclick = () => { folder.blur(); send("key", "folder"); };
let was = {};
listen("words", s => {
  $("gone").hidden = !!s;
  if (!s) return;
  root.dataset.scene = s.scene;
  // A light round each button shows it does something right now. The big one glows gently while Renou waits, and quickly while it hears someone
  const now = Object.fromEntries([s.button, ...s.small].filter(Boolean).map(([label, key]) => [key, label]));
  for (const key in caps) caps[key].parentElement.classList.toggle("lit", key in now);
  document.querySelector("#renou .eye").classList.toggle("open", !s.covered);

  plan.hidden = !s.plan;
  if (s.plan) {
    const { session, did, ready, notes } = s.plan, busy = !ready && s.scene !== "idle";
    plan.querySelector("h2").textContent = `Session ${session}${did ? " is done" : ""}`;
    if (notes.join() !== was.notes) plan.querySelector("ul").replaceChildren(...notes.map(n => make("li", "", n)));
    next.disabled = !ready;
    plan.querySelector("p").textContent = busy ? "You can go on once this one is over." : ready && s.scene !== "idle" ? `Session ${session + 1} starts as soon as you click.` : did ? `Renou's big button does session ${session} again.` : `Do session ${session} first, with Renou's big button.`;
  }

  $("test").hidden = !s.tape;
  if (s.tape) {
    const { on, wanted, stopping, note, saved } = s.tape;
    if (!alone) tape(s.tape, 1920, 1230);          // as wide and high as the room is
    take.textContent = stopping ? "Stopping…" : on ? "Stop recording" : wanted ? "Starting…" : "Record";
    take.disabled = stopping || wanted && !on;
    $("test").classList.toggle("on", on);
    $("test").querySelector("h2").textContent = on ? `Recording ${Math.floor(s.tape.s / 60)}:${String(s.tape.s % 60).padStart(2, "0")}` : "Test mode";
    $("test").querySelector("p").textContent = note;
    folder.hidden = !saved;
  }

  const idle = s.scene === "idle", hearing = idle ? !!s.wake : s.commanding && Object.keys(now).length > 0;
  $("mic").classList.toggle("on", hearing);
  $("mic").lastElementChild.textContent = !hearing ? "Mic off" : s.hearing ? "Hearing you" : "Listening";
  root.classList.toggle("hearing", hearing && !!s.hearing);
  const words = !hearing ? [] : idle ? [s.wake] : [...Object.values(now), "What can I say"];
  if (words.join() !== was.words) $("say").querySelector("ul").replaceChildren(...words.map(w => {
    const li = make("li"), b = make("button", "", `“${w}”`);
    b.onclick = () => { b.blur(); send("said", w.toLowerCase()); };
    li.append(b); return li;
  }));
  $("say").classList.toggle("none", !words.length);
  $("say").querySelector("p").textContent = s.sim ? "Simulation: click one to pretend to say it." : "Say it, or something like it. Clicking one does the same.";

  // Whatever pressed it, the button on screen goes down: a click, a key, or later the real one
  if (was.last !== undefined && s.last[0] !== was.last && !s.last[2] && caps[s.last[1]]) {
    const cap = caps[s.last[1]];
    cap.classList.add("down"); setTimeout(() => cap.classList.remove("down"), 170);
  }
  was = { words: words.join(), last: s.last[0], notes: s.plan && s.plan.notes.join() };
});
