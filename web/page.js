// The TV. Draws whatever state the Python side sends. No measuring or deciding happens here, and nothing can be clicked.
"use strict";
let S = null, picture = null, before = {}, demoFrom = 0, view = null;

// ---- sounds: short, low and soft, never over the voice's cues
let audio;
function tone(notes, gap = .11, loud = .16) {
  audio = audio || new AudioContext();
  if (audio.state !== "running") { audio.resume(); return; }
  notes.forEach((f, i) => {
    const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + i * gap;
    o.frequency.value = f; o.type = "sine";
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(loud, t + .012); g.gain.exponentialRampToValueAtTime(.0001, t + .38);
    o.connect(g).connect(audio.destination); o.start(t); o.stop(t + .4);
  });
}

// ---- words
const curl = text => String(text ?? "").replaceAll("'", "’");
const put = (el, text) => { text = curl(text); if (el.textContent !== text) { el.textContent = text; return true; } };
const replay = (el, name) => { el.classList.remove(name); void el.offsetWidth; el.classList.add(name); };
// The largest size that fits the space the scene leaves for it
function fit(el, sizes, room) {
  el.style.fontSize = "";
  for (const size of sizes) { el.style.fontSize = size + "rem"; if (el.offsetHeight <= room * rem()) break; }
}
// Centre the digits by their ink: a 1 has a wide blank side, and a degree sign should hang outside
const ruler = document.createElement("canvas").getContext("2d");
function centre(el) {
  const c = getComputedStyle(el), text = el.textContent;
  ruler.font = `${c.fontWeight} ${c.fontSize} ${c.fontFamily}`; ruler.letterSpacing = c.letterSpacing;
  const all = ruler.measureText(text).width, ink = ruler.measureText(text.replace("°", ""));
  el.style.translate = `${(all - ink.actualBoundingBoxRight + ink.actualBoundingBoxLeft) / 2}px`;
}
const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize);
// The caption's window is always as wide. Only a long sentence gets smaller letters
function refit(scene) {
  const el = $("caption"), bare = scene === "idle" || root.classList.contains("shut");
  el.style.top = "";
  if (scene === "idle") { el.style.fontSize = ""; return; }
  // Without the camera the title is large, and may be one line or three: the words go under it, wherever it ends
  const under = $("what").offsetTop + $("what").offsetHeight + 1.4 * rem();
  if (bare) el.style.top = under / rem() + "rem";
  fit(el, [2.5, 2.1, 1.9], bare ? 31.6 - under / rem() : scene === "rest" ? 8.8 : scene === "learn" ? 17.6 : 21);
}
// Words from Renou, or from the title: never the same thing twice
const TITLES = { idle: () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"; }, paused: s => s.why_paused === "covered" ? "I can’t see you" : "Paused" };
for (const cap of document.querySelectorAll("#who .cap")) cap.append(mark(cap.classList.contains("space") ? "space" : "more"));
const SAME = { go: 1, done: 1, ask: 1 }, SAID = ["foot", "chair", "free"];      // only said, there's no button: by the helper, or to change over to the chair
const NAMED = ["idle", "results", "ask", "paused", "rest", "where", "help", "check", "who", "health", "goodbye"];      // a moment to read, so each button has its words beside it

function words(s) {
  const p = before, scene = s.scene;
  root.dataset.scene = scene; root.dataset.step = s.step;
  const shut = scene === "who" || scene === "health" || scene === "goodbye" || scene === "where" || (scene === "paused" && s.why_paused === "covered");
  root.classList.toggle("shut", shut);
  root.dataset.look = scene === "go" && s.moving ? "dark" : "light";
  document.querySelector("#lens .eye").classList.toggle("open", !s.covered);
  put($("title"), (TITLES[scene] || (() => s.title))(s));
  let caption = s.caption;
  if (scene === "idle") caption = s.wake ? `Say “${s.wake}”` : "Press the button";
  if (scene === "setup" && s.hint) caption = s.hint;        // one thing at a time: what to fix, or "hold still"
  // Not twice: "Ready?" is in the dial, and "Is someone with you?" is the title
  if (["ready", "check", "help", "health"].includes(scene) || scene === "who" && s.button) caption = "";
  put($("hint"), ["idle", "go"].includes(scene) ? s.hint : "");
  const mic = s.commanding && (s.button || s.small.length);
  put($("camera").lastElementChild, s.covered ? (mic ? "Camera covered, mic on" : "Camera covered") : mic ? "Camera, mic on" : "Camera on");
  $("camera").classList.toggle("on", !s.covered);

  const at = s.rail.findIndex(r => r[1] === "now");
  put($("where"), at < 0 || $("hint").textContent ? "" : `Exercise ${at + 1} of ${s.rail.length}`);

  // Inside the dial: a number, or a word. The one that says to begin fills it, and turns the whole dial over
  const counting = ["go", "done", "rest", "ask"].includes(scene), going = scene === "go" && s.go && s.go[1] < 1.5;
  const big = scene === "ready" ? "Ready" : going ? s.go[0] : scene === "rest" ? "Rest" : counting ? s.big : "", word = /[a-z]/i.test(big);
  $("dial").classList.toggle("go", !!going);
  $("count").classList.toggle("none", !big);
  if (put($("big"), big)) {
    $("big").classList.toggle("long", big.length > 2 && !word); $("big").classList.toggle("word", word); $("big").classList.toggle("wide", word && big.length > 3);
    centre($("big"));
    if (scene === "go" && p.scene === "go" && ["stands", "of 5", "of 10", "steps"].includes(s.unit) && +big > 0) { replay($("big"), "pop"); if (s.unit !== "steps") tone([523], 0, .13); }
  }
  put($("unit"), word ? "" : big && !big.endsWith("°") ? s.unit : "");
  put($("clock"), going || scene === "paused" ? "" : s.clock);
  $("count").classList.toggle("timed", !!$("clock").textContent);
  $("about").hidden = !(s.about && big && !word);

  // What can be done now. It's what to say, in quotes, and where there's time to read, small beside it, which button does the same.
  // Without a microphone it's the other way round: the marks on Renou's buttons, and the words only to tell them apart
  const first = scene === "learn" && at === 0, ways = JSON.stringify([scene, s.button, s.small, s.commanding, s.wake, s.assisted, first]);
  if (ways !== p.ways) {
    const onCards = ["who", "check", "health"].includes(scene), named = NAMED.includes(scene);
    const talk = s.commanding && scene !== "idle";
    root.classList.toggle("talk", talk);
    // While they're moving only what's needed then. "Finish" can still be said, and its button still works
    const pressable = [s.button, ...s.small].filter(b => b && (talk ? b[1] !== "foot" && (named || b[1] !== "end") : !SAID.includes(b[1])) && !(onCards && b[1] !== "end"));
    // Always in the same order as on Renou. In a list Finish comes last, apart from the rest
    const order = named ? ["space", "chair", "free", "skip", "more", "end"] : ["end", "space", "skip", "more"];
    pressable.sort((a, b) => order.indexOf(a[1]) - order.indexOf(b[1]));
    const list = labels => labels.map(b => `“${b}”`).join(", ").replace(/, ([^,]*)$/, " or $1");
    put($("how"), !pressable.length ? "" : scene === "idle" ? (s.wake ? "or press" : "") : !s.commanding ? "" : onCards ? (s.button ? "Listening" : "")
      : !s.button ? "" : named ? "Say" : first ? "You can also say " + list(["Say that again", "What can I say"]) : "");
    $("ways").className = $("panel").className = named ? "named" : "";
    $("ways").replaceChildren(...pressable.map(([label, key]) => {
      const li = make("li", key), cap = make("i", "cap " + key);
      if (talk) { li.append(make("span", "", curl(`“${key === "free" ? "Without my chair" : label}”`))); if (named && !SAID.includes(key)) { cap.append(mark(key)); li.append(cap); } return li; }
      cap.append(mark(key));
      li.append(cap); named ? li.append(scene === "idle" && key === "space" ? "on Renou" : curl(label)) : key === "more" ? li.append(curl(label)) : li.setAttribute("aria-label", label);
      return li;
    }));
    if (talk && !named && pressable.length) { const ear = make("i", "ear"); ear.append(make("b"), make("b"), make("b")); $("ways").prepend(ear); }
    const theirs = s.commanding ? s.small.filter(b => b[1] === "foot").map(b => `“${b[0]}”`) : [];
    put($("helper"), [s.assisted ? "With a hand" : "", theirs.length ? "Someone else can say " + theirs.join(" or ") : ""].filter(Boolean).join(". "));
  }
  root.classList.toggle("hearing", !!s.hearing);
  if (scene !== p.scene || caption !== p.caption || s.moving !== p.moving) sideways(s, p.scene);
  if (put($("caption"), caption) || scene !== p.scene || ways !== p.ways) { refit(scene); if (caption !== p.caption) replay($("caption"), "new"); }
  care(s, scene, p);
  const rows = JSON.stringify(s.rows || []);
  if (rows !== p.rows) {
    $("rows").replaceChildren(...(s.rows || []).map(row));
    $("note").replaceChildren(...((s.rows || []).some(r => r[3]) ? [make("b", "", "Bold"), ": worth showing your doctor. "] : ["Measured at home. "]), "Not a diagnosis.");
    put($("day"), new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }));
  }
  if (scene === "results" && s.summary) {
    // Something that happened comes before anything they did, and what they did goes under it
    const cut = s.summary.event.indexOf(". ") + 1, what = s.summary.event.slice(0, cut), so = s.summary.event.slice(cut + 1);
    put($("results").querySelector("h1"), what || s.summary.did); put($("better"), what ? so : s.summary.better);
    const dose = s.summary.practise.indexOf(". ") + 1 || 999;
    if (before.practise !== s.summary.practise) $("practise").replaceChildren(s.summary.practise.slice(0, dose), ...(dose < 999 ? [make("small", "", s.summary.practise.slice(dose + 1))] : [])); $("todo").hidden = !s.summary.practise; put($("again"), s.summary.when);
    $("results").classList.toggle("sending", !!s.square); $("results").classList.toggle("short", !s.summary.practise && (s.summary.better || "").length < 45);
    if (s.square) drawSquare(s.square);
    roomy();
  }

  if (p.last !== undefined && s.last[0] !== p.last && s.last[2]) { put($("heard"), s.last[1] === "unclear" ? s.last[2] : `“${s.last[2]}”`); replay($("heard"), "show"); }

  const part = s.step + (s.live.stage ?? "") + (["learn", "rest", "go", "ask"].includes(scene) ? scene : "");
  if (part !== p.part) demoFrom = performance.now();
  // What the picture shows: a clock, Renou or the person. It fades in when that changes
  if (scene === "who" && p.asks !== s.step) {
    $("who").classList.remove("new", "chosen"); replay($("who"), "new");
    [...$("who").querySelectorAll("p")].forEach((words, i) => { put(words.lastElementChild, s.commanding ? `“${s.cards[i]}”` : s.cards[i]); words.nextElementSibling.innerText = s.about_cards[i].replace("|", "\n"); });
  }
  $("who").classList.toggle("chosen", scene === "who" && s.picked != null);
  $("who").dataset.picked = s.picked;
  const shows = scene === "idle" || scene === "goodbye" ? "clock" : shut ? "renou" : "person";
  if (shows !== p.shows) replay($("view"), "new");
  if (p.scene && p.scene !== scene) {
    reset();
    if (scene === "done" && s.complete && p.scene === "go") tone([392, 523, 659]);
    if (scene === "check") tone([440, 440], .3);
    if (scene === "idle") view = panX = null;
  }
  const holds = (s.live.holds || []).length;
  if (scene === "go" && SAME[p.scene] && holds > p.holds) tone([523, 659]);
  before = { practise: scene === "results" && s.summary ? s.summary.practise : null, scene, caption, moving: s.moving, shows, ways, rows, part, holds, last: s.last[0], asks: scene === "who" ? s.step : null };
}

// The results' words all have to fit beside the list, however much there is to say
function roomy() {
  const box = $("results"), words = box.querySelector("header");
  box.classList.remove("tight");
  if (words.scrollHeight > words.clientHeight + 1) { box.classList.remove("short"); box.classList.add("tight"); }
}

// The dial and the words go beside the person, never over them: if they're standing on the left, the two sides change places.
// It's settled before they begin. Nothing jumps across the screen while they're moving, or while they're reading
function sideways(s, from) {
  const still = ["ready", "go", "done", "ask"];
  if (root.classList.contains("shut") || ["idle", "results"].includes(s.scene)) { root.classList.remove("flip"); return; }
  const walking = s.step === "side_step" && s.scene === "go" && !s.moving;             // going round to the other side of the chair
  if (still.includes(s.scene) && still.includes(from) && !walking) return;
  const kp = (s.kp || []).filter(seen), T = torso(s.kp || []);
  if (!kp.length || !picture) return;
  const w = $("view").clientWidth, k = $("view").clientHeight, ox = pan(s, k, w), side = 30 * rem();
  const xs = kp.map(p => ox + (s.mirror ? s.aspect - p[0] : p[0]) * k), wide = .15 * (T || 0) * k;
  const left = Math.max(side - Math.min(...xs) + wide, 0), right = Math.max(Math.max(...xs) + wide - (w - side), 0), now = root.classList.contains("flip");
  root.classList.toggle("flip", now ? right <= left + rem() : left > right + rem());
}
// "Are you all right?" and what to do if not. It's the only thing on the screen, large enough to read from the floor
function care(s, scene, p) {
  if (!["check", "help", "health"].includes(scene)) return;
  const box = $("care"), [first, how, not] = scene === "help" ? s.help : [s.caption, s.also, ""];
  put(box.querySelector("h1"), first); put(box.querySelector("p"), how); put(box.querySelector("small"), not);
  box.querySelector("ul").hidden = scene === "health" && !s.cards.length;
  if (scene !== p.scene) box.querySelector("ul").replaceChildren(...(scene === "check" ? [s.button, s.small[0]] : scene === "health" ? [["Yes", "space"], ["No", "more"]] : []).map(([label, key]) => {
    const li = make("li", key), cap = make("i", "cap " + key); cap.append(mark(key)); li.append(cap, make("span", "", curl(s.commanding ? `“${label}”` : label))); return li;
  }));
}
// Each little square is a whole number of pixels, or a phone has trouble with it
function drawSquare(rows) {
  const c = $("square"), g = c.getContext("2d"), n = rows.length + 8, d = devicePixelRatio || 1, z = Math.floor(31 * rem() * d / n), key = rows.join() + z;
  if (c.dataset.key === key) return;
  c.dataset.key = key; c.width = c.height = n * z; c.style.width = c.style.height = n * z / d + "px";
  g.fillStyle = "#ffffff"; g.fillRect(0, 0, n * z, n * z); g.fillStyle = "#3f3734";
  rows.forEach((row, y) => [...row].forEach((v, x) => v === "1" && g.fillRect((x + 4) * z, (y + 4) * z, z, z)));
}

function row([label, value, note, discuss, trend], i) {
  const li = make("li", value === "skipped" ? "skipped" : discuss ? "discuss" : ""); li.classList.toggle("trend", trend.length > 1);
  li.style.animationDelay = i * 90 + "ms";
  const number = make("b"); number.append(...(value.includes("   ") ? value.split(/ {3,}/).map(v => make("i", "", v)) : [value]));      // left and right each have a column
  li.append(make("span", "", label), number);
  const box = document.createElement("div"); li.append(box);
  if (trend.length > 1) {
    const lo = Math.min(...trend), hi = Math.max(...trend), at = trend.map((v, k) => [4 + 92 * k / (trend.length - 1), hi === lo ? 13 : 23 - 20 * (v - lo) / (hi - lo)]);
    const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), line = document.createElementNS(ns, "polyline"), dot = document.createElementNS(ns, "circle");
    svg.setAttribute("viewBox", "0 0 100 26"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", "Last sessions: " + trend.join(", "));
    line.setAttribute("points", at.map(p => p.join()).join(" ")); line.setAttribute("class", "line");
    dot.setAttribute("cx", at.at(-1)[0]); dot.setAttribute("cy", at.at(-1)[1]); dot.setAttribute("r", 4); dot.setAttribute("class", "dot");
    svg.append(line, dot); box.append(svg);
  }
  li.append(make("em", "", note));
  return li;
}

// ---- drawing
function sized(canvas) {
  const w = canvas.clientWidth, h = canvas.clientHeight, d = devicePixelRatio || 1, g = canvas.getContext("2d");
  if (canvas.width !== Math.round(w * d) || canvas.height !== Math.round(h * d)) { canvas.width = Math.round(w * d); canvas.height = Math.round(h * d); }
  g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h);
  return [g, w, h];
}
const BONES = [[11, 12], [23, 24], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 25], [25, 27], [24, 26], [26, 28]];

// The camera sees far more than the person, so show the part they're in, full height. It follows them only when
// they really move: a picture that sways would be no help for balancing.
let panX = null, shown = [], theirs = [], held = 0, holdAt = null;
function pan(s, k, w) {
  const xs = [11, 12, 15, 16, 23, 24].map(i => s.kp?.[i]).filter(seen).map(p => s.mirror ? s.aspect - p[0] : p[0]);
  if (s.scene === "fit") panX = s.aspect / 2;               // the outline is in the middle of the picture, so that stays put
  else if (xs.length) { const to = (Math.min(...xs) + Math.max(...xs)) / 2; if (panX === null) panX = to; if (Math.abs(to - panX) > .06) panX += (to - panX) * (1 - Math.exp(-tick / .7)); }
  const wide = k * s.aspect;
  return wide <= w ? (w - wide) / 2 : clamp(w / 2 - (panX ?? s.aspect / 2) * k, w - wide, 0);
}
// While finding a place for Renou: the shape to stand or sit in, from head to feet, as Renou would see someone in the right
// place. A figure in one colour, made a little fatter, with the figure cut out
const shapes = {}, FLOOR = .955, TALL = .74;           // where its feet are and how tall it is, in picture heights
function drawOutline(g, w, h, pose, fits) {
  const key = [pose, fits, w, h].join();
  if (!shapes[key]) {
    const solid = document.createElement("canvas"), ring = document.createElement("canvas"), d = devicePixelRatio || 1;
    for (const c of [solid, ring]) { c.width = w * d; c.height = h * d; }
    const a = solid.getContext("2d"), b = ring.getContext("2d"), u = h * TALL, wide = rem() * .32 * d;
    a.setTransform(d, 0, 0, d, 0, 0);
    wear(Array(13).fill(fits ? "#70d3e4" : "#ffffff"));
    const apart = pose === "sit" ? .1 : .07, feet = [[apart, .04, 0], [-apart, .04, 0]], j = pose === "sit" ? body({ hip: [0, .30, SEAT], raise: [14, 14], feet }) : body({ raise: pose === "arms" ? [168, 168] : [16, 16], feet });
    if (pose === "sit") chair(a, p => [w / 2 + p[0] * u * 1.25, h * FLOOR - (p[1] - p[2] * .15) * u], u, 0);
    paint(a, j, p => [w / 2 + p[0] * u, h * FLOOR - (p[1] - p[2] * .15) * u], u);
    for (let i = 0; i < 24; i++) b.drawImage(solid, Math.cos(i * TURN / 24) * wide * 2.4, Math.sin(i * TURN / 24) * wide * 2.4);
    b.globalCompositeOperation = "destination-out";
    for (let i = 0; i < 24; i++) b.drawImage(solid, Math.cos(i * TURN / 24) * wide * 1.2, Math.sin(i * TURN / 24) * wide * 1.2);
    shapes[key] = ring;
  }
  g.drawImage(shapes[key], 0, 0, w, h);
}
function drawView(s) {
  const [g, w, h] = sized($("view")), flip = x => s.mirror ? s.aspect - x : x;
  if (!picture) { if (s.kp) drawBody(g, w, h, s, flip); return; }
  const k = h, ox = pan(s, k, w);
  g.save();
  if (s.mirror) { g.translate(2 * ox + k * s.aspect, 0); g.scale(-1, 1); }
  g.drawImage(picture, ox, 0, k * s.aspect, k);
  g.restore();
  const at = p => [ox + flip(p[0]) * k, p[1] * k];
  // The helper's is thinner and gray: Renou sees them, but it's the white one that's measured
  theirs = s.other ? skeleton(g, at, s.other, theirs, k, "#b0a59e", .75) : [];
  shown = s.kp ? skeleton(g, at, s.kp, shown, k, "#ffffff", 1) : [];
  drawHold(g, s, at, (torso(s.kp || s.other || []) || .2) * k);
  if (s.scene === "fit" && s.live.outline) drawOutline(g, w, h, s.live.outline, s.live.fits);
  if (!s.kp) return;
  makeWay(s, at);
  if (s.guide_y != null) kneeLine(g, w, s.guide_y * k);
}
function skeleton(g, at, kp, shown, k, colour, wide) {
  const T = (torso(kp) * k || 100) * wide;
  // Each joint fades in and out rather than popping
  shown = kp.map((p, i) => clamp((shown[i] || 0) + (seen(p) ? 1 : -1) * tick / .18));
  g.lineCap = "round";
  for (const [ink, w] of [["#3f3734", .06], [colour, .03]]) {
    g.strokeStyle = ink; g.lineWidth = Math.max(T * w, 2);
    for (const [a, b] of BONES) if (shown[a] && shown[b]) { g.globalAlpha = Math.min(shown[a], shown[b]); g.beginPath(); g.moveTo(...at(kp[a])); g.lineTo(...at(kp[b])); g.stroke(); }
  }
  g.fillStyle = colour;
  for (const i of new Set(BONES.flat())) if (shown[i]) { g.globalAlpha = shown[i]; g.beginPath(); g.arc(...at(kp[i]), Math.max(T * .035, 3), 0, 7); g.fill(); }
  g.globalAlpha = 1;
  return shown;
}
// A ring where one of them is holding on to the other: this is what makes the exercise "assisted"
function drawHold(g, s, at, T) {
  if (s.touch) holdAt = s.touch;
  held = clamp(held + (s.touch ? 1 : -1) * tick / .25);
  if (!held || !holdAt) return;
  g.globalAlpha = held;
  for (const [ink, wide] of [["#3f3734", .07], ["#70d3e4", .035]]) { g.strokeStyle = ink; g.lineWidth = Math.max(T * wide, 3); g.beginPath(); g.arc(...at(holdAt), T * .2, 0, 7); g.stroke(); }
  g.globalAlpha = 1;
}
// The window that says which exercise it is gets out of the way when a head or a hand is behind it
let hidden = 0;
function makeWay(s, at) {
  const box = $("what"), r = box.getBoundingClientRect(), v = $("view").getBoundingClientRect(), gap = 1.2 * rem();
  // The head is a bit above the shoulders: side on, the face itself is often not tracked
  const parts = [...[15, 16].map(i => s.kp[i]), ...[11, 12].map(i => s.kp[i] && [s.kp[i][0], s.kp[i][1] - .5 * torso(s.kp), s.kp[i][2]])];
  const behind = parts.some(p => { if (!seen(p)) return false; const [x, y] = at(p); return x + v.left > r.left - gap && x + v.left < r.right + gap && y + v.top < r.bottom + gap; });
  if (behind) hidden = last + 900;                    // and waits a moment before coming back, so it doesn't flicker
  box.classList.toggle("aside", last < hidden);
}
// The frame round the buttons is light gray over a dark part of the picture and dark gray over a light one,
// so it stands out in any room. It needs a clear reason to change, or it would flicker as someone moves
const swatch = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
const linear = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
const LIGHT = .676, DARK = .039;                        // how bright --grey-200 and --grey-900 are, 0 to 1
let looked = 0;
function suitButtons() {
  if (last - looked < 250) return;
  looked = last;
  const box = $("ways"), r = box.getBoundingClientRect(), v = $("view"), a = v.getBoundingClientRect(), look = getComputedStyle(v), d = v.width / a.width, n = 12;
  if (!r.width) return;
  swatch.canvas.width = swatch.canvas.height = n;
  swatch.fillStyle = getComputedStyle($("stage")).backgroundColor; swatch.fillRect(0, 0, n, n);
  if (look.visibility === "visible") { swatch.globalAlpha = +look.opacity; swatch.drawImage(v, (r.left - a.left) * d, (r.top - a.top) * d, r.width * d, r.height * d, 0, 0, n, n); }
  const p = swatch.getImageData(0, 0, n, n).data;
  let behind = 0;
  for (let i = 0; i < p.length; i += 4) behind += (.2126 * linear(p[i]) + .7152 * linear(p[i + 1]) + .0722 * linear(p[i + 2])) / (n * n);
  const light = (LIGHT + .05) / (behind + .05), dark = (behind + .05) / (DARK + .05), now = box.classList.contains("light");
  if (now ? dark > light * 1.3 : light > dark * 1.3) box.classList.toggle("light", !now);
}
const torso = kp => kp.length && Math.hypot((kp[11][0] + kp[12][0] - kp[23][0] - kp[24][0]) / 2, (kp[11][1] + kp[12][1] - kp[23][1] - kp[24][1]) / 2);
function kneeLine(g, w, y) {
  g.strokeStyle = "#ffffff"; g.lineWidth = 3; g.setLineDash([14, 14]); g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); g.setLineDash([]);
}

// No video (simulation, or FEED_MODE "skeleton"): draw a person, framed to fill the stage
function drawBody(g, w, h, s, flip) {
  const flat = s.kp.map(p => [flip(p[0]), p[1], p[2]]);
  const j = fromJoints(flat, s.mirror);
  if (!j) return;
  const legs = j.K[0] || j.K[1], top = j.chest[1] - 1.5 * j.torso, low = legs ? Math.max(...[...j.A, ...j.K].filter(Boolean).map(p => p[1])) + .2 * j.torso : j.hip[1] + .55 * j.torso;
  if (!view) view = { top, low, x: j.hip[0] };
  view.top += (Math.min(view.top, top) - view.top) * .1; view.low += (Math.max(view.low, low) - view.low) * .1;
  view.x += (j.hip[0] - view.x) * .04;
  const k = Math.min(h / (view.low - view.top), w / (3.3 * j.torso)), at = p => [w / 2 + (p[0] - view.x) * k, h - (view.low - p[1]) * k];
  if (legs) { g.fillStyle = css("--line"); g.beginPath(); g.ellipse(at(j.hip)[0], h - .16 * j.torso * k, .75 * j.torso * k, .1 * j.torso * k, 0, 0, 7); g.fill(); }
  // Legs out of view: carry the body on past the bottom edge, as a picture cropped at the hips would
  if (!legs) j.K = j.H.map(p => p && [p[0], view.low + j.torso, 0]);
  makeWay(s, p => at([flip(p[0]), p[1]]));
  const o = s.other && fromJoints(s.other.map(p => [flip(p[0]), p[1], p[2]]), s.mirror);
  if (o) {
    if (!(o.K[0] || o.K[1])) o.K = o.H.map(p => p && [p[0], view.low + o.torso, 0]);
    wear(FRIEND); paint(g, o, at, o.torso * k / .30);
  }
  wear(PERSON);
  paint(g, j, at, j.torso * k / .30);
  drawHold(g, s, p => at([flip(p[0]), p[1]]), j.torso * k);
  if (s.scene === "fit" && s.live.outline) drawOutline(g, w, h, s.live.outline, s.live.fits);
  if (s.guide_y != null) kneeLine(g, w, at([0, s.guide_y])[1]);
}

// Frozen in one pose: how to start, or how to stay
const HELD_AT = { start: () => 0, end: s => s.step === "meet" ? 2 : 3 };
// The coach shows the movement large while it's explained, then from inside the dial until there's something to measure
const coaching = s => ["setup", "place", "fit"].includes(s.scene) || (["ask", "done"].includes(s.scene) && !s.big && !s.complete) || (s.scene === "go" && (s.step === "reach" ? s.live.sub !== "reach" : s.step === "turn" && s.live.angle === undefined));

let last = 0;
function frame(now) {
  requestAnimationFrame(frame);
  tick = Math.min((now - last) / 1000, .1); last = now;
  if (!S) return;
  const scene = S.scene, bare = scene === "idle" || root.classList.contains("shut") || scene === "results", coach = (g, w, h, name, small) => drawDemo(g, w, h, name, HELD_AT[S.pose] ? HELD_AT[S.pose](S) : Math.max(now - demoFrom, 0) / 1000, S.live.stage || 0, root.dataset.look === "dark", css("--line"), { small, hold: S.hold, near: S.chair && !S.hold, still: !!HELD_AT[S.pose] });
  if (scene === "idle" || scene === "goodbye") { const [g, w, h] = sized($("view")); drawClock(g, w, h); }
  if (scene !== "idle" && scene !== "results") suitButtons();
  if (scene === "where") { const [g, w, h] = sized($("spot")); drawPlace(g, w, h, css("--line"), rem()); }
  if (scene === "who") for (const [id, two] of [["me", false], ["us", true]]) { const [g, w, h] = sized($(id)); ({ support: drawSupport, seated: drawSeated, doctor: (g, w, h, two, t, shade) => two ? drawSeated(g, w, h, false, t, shade) : drawWho(g, w, h, false, t, shade) }[S.step] || drawWho)(g, w, h, two, now / 1000, css("--line")); }
  if (bare) return;
  drawView(S);
  if (scene === "rest") { const [g, w, h] = sized($("coming")); coach(g, w, h, S.next); }
  const [g, w, h] = sized($("ring"));
  if (scene === "learn") coach(g, w, h, S.step);
  else {
    drawDial(g, w, S, coaching(S) && (() => { g.translate(w * .1, w * .1); coach(g, w * .8, w * .8, S.step, true); }));
  }
}
requestAnimationFrame(frame);

listen("stream", (s, bitmap) => {
  if (picture) picture.close();
  picture = bitmap || null;
  $("gone").hidden = !!s;
  S = s; if (s) words(s);
  if (s && window === window.top) tape(s.tape, 1920, 1080);            // test mode, with a real TV: the TV's window records itself
});
addEventListener("resize", () => { refit(root.dataset.scene); centre($("big")); });
