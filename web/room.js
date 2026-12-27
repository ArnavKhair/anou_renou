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
let was = {};
listen("words", s => {
  $("gone").hidden = !!s;
  if (!s) return;
  root.dataset.scene = s.scene;
  // A light round each button shows it does something right now. The big one is Renou's face: orange waiting, teal once it's on
  const now = Object.fromEntries([s.button, ...s.small].filter(Boolean).map(([label, key]) => [key, label]));
  for (const key in caps) caps[key].parentElement.classList.toggle("lit", key in now);
  document.querySelector(".halo").classList.toggle("teal", !["idle", "paused"].includes(s.scene));
  document.querySelector("#renou .eye").classList.toggle("open", !s.covered);

  const idle = s.scene === "idle", hearing = idle ? !!s.wake : s.commanding && Object.keys(now).length > 0;
  $("mic").classList.toggle("on", hearing);
  $("mic").lastElementChild.textContent = hearing ? "Listening" : "Mic off";
  const words = !hearing ? [] : idle ? [s.wake] : Object.values(now);
  if (words.join() !== was.words) $("say").querySelector("ul").replaceChildren(...words.map(w => {
    const li = make("li"), b = make("button", "", `“${w}”`);
    b.onclick = () => { b.blur(); send("said", w.toLowerCase()); };
    li.append(b); return li;
  }));
  $("say").classList.toggle("none", !words.length);
  $("say").querySelector("p").textContent = s.sim ? "Simulation: click one to pretend to say it." : "Say it out loud, or click to try it.";

  // Whatever pressed it, the button on screen goes down: a click, a key, or later the real one
  if (was.last !== undefined && s.last[0] !== was.last && !s.last[2] && caps[s.last[1]]) {
    const cap = caps[s.last[1]];
    cap.classList.add("down"); setTimeout(() => cap.classList.remove("down"), 170);
  }
  was = { words: words.join(), last: s.last[0] };
});
