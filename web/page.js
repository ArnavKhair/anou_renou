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
const put = (el, text) => { text = String(text ?? "").replaceAll("'", "’"); if (el.textContent !== text) { el.textContent = text; return true; } };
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
// The caption's window hugs its words: balanced lines are often shorter than the space they were given
function refit(scene) {
  const el = $("caption"), bare = scene === "idle" || root.classList.contains("shut");
  el.style.width = "";
  if (scene === "idle") { el.style.fontSize = ""; return; }
  fit(el, bare ? [3, 2.7, 2.4] : [2.7, 2.4, 2.1, 1.9], bare ? 14.6 : 11.6);
  if (bare || !el.textContent) return;
  const words = document.createRange(), pad = getComputedStyle(el);
  words.selectNodeContents(el);
  el.style.width = Math.ceil(words.getBoundingClientRect().width + parseFloat(pad.paddingLeft) + parseFloat(pad.paddingRight) + 1) + "px";
}
const TITLES = { idle: () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"; }, paused: () => "Paused" };
const CLEAR = "Clear space around you", BY = (alone, chair) => !alone ? "Helper to one side" : chair ? "Chair within reach" : CLEAR;
const HOLD = "Hand on your chair";
const FACTS = (alone, hold, chair) => ({
  chair_stand: ["30 seconds", "In your chair", "As many as you can"], five_stand: ["Five times", "In your chair", "As fast as feels safe"],
  tug: ["One time", BY(alone, chair), "Your normal pace"], arm_raise: ["One time", hold ? "In your chair" : chair ? "Sitting or standing" : "Standing"],
  balance: [alone || hold ? "Three ways to stand" : "Four ways to stand", "10 seconds each", hold ? HOLD : BY(alone, chair)], turn: ["Once each way", BY(alone, chair), "No hurry"],
  reach: ["Three tries", alone ? BY(alone, chair) : "Helper behind you", "Feet stay still"], step_test: ["1 minute", "Rest any time", chair ? "Hold on if needed" : "Your own pace"],
  dual_task: ["Twice, 30 seconds each", "Your own pace"], easy_stand: ["Five times", "In your chair", "Push with your hands"],
  heel_raise: ["Ten times", hold ? HOLD : chair ? "Chair within reach" : BY(alone, chair)], side_step: [hold ? "Five times each side" : "Ten times", hold ? HOLD : "Space on both sides"],
  back_step: ["Ten times", BY(alone, chair), "Clear floor behind you"], short_march: ["45 seconds", HOLD, "Stop any time"] });
// What to have beside them stands out
const LOUD = [CLEAR, "Chair within reach", "Helper to one side", "Helper behind you", "Hand on your chair"];
for (const cap of document.querySelectorAll("#who .cap")) cap.append(mark(cap.classList.contains("space") ? "space" : "more"));
const SAME = { go: 1, done: 1 }, HELPERS = ["foot"];      // said by the helper; there's no button for it

function words(s) {
  const p = before, scene = s.scene;
  root.dataset.scene = scene; root.dataset.step = s.step;
  const shut = scene === "who" || scene === "uncover" || scene === "cover" || (scene === "paused" && s.why_paused === "covered");
  root.className = shut ? "shut" : "";
  document.querySelector("#lens .eye").classList.toggle("open", !s.covered);
  put($("title"), (TITLES[scene] || (() => s.title))());
  let caption = s.caption;
  if (scene === "idle") caption = s.wake ? `Say “${s.wake}”` : "Press the button";
  if (scene === "setup" && s.hint) caption = s.hint;        // one thing at a time: what to fix, or "hold still"
  if (scene === "paused" && s.why_paused !== "helper") caption = s.why_paused === "covered" ? "Uncover the camera to start this part again." : "Take your time. We’ll start this part again.";
  // Not twice: "Ready?" is in the dial, and "Is someone with you?" is the title
  if (scene === "ready" || scene === "who" && s.button) caption = "";
  put($("hint"), scene === "idle" ? "A few gentle movements, to see how you’re doing." : scene === "go" ? s.hint : "");
  const mic = s.commanding && (s.button || s.small.length);
  put($("camera").lastElementChild, s.covered ? (mic ? "Camera covered, mic on" : "Camera covered") : mic ? "Camera, mic on" : "Camera on");
  $("camera").classList.toggle("on", !s.covered);

  const rail = JSON.stringify(s.rail), at = s.rail.findIndex(r => r[1] === "now");
  if (rail !== p.rail) $("rail").replaceChildren(...s.rail.map(([name, state]) => make("li", state, `${name}: ${state}`)));
  put($("where"), at < 0 ? "" : `${at + 1} of ${s.rail.length}`);

  // Inside the dial: a number, or a word. While balancing, the middle is needed for the dot
  const counting = ["go", "done", "rest", "ask"].includes(scene), dot = scene === "go" && s.step === "balance", going = scene === "go" && s.since_go < .9 && !["balance", "turn", "reach"].includes(s.step);
  const big = scene === "ready" ? "Ready" : going ? "Go" : counting && !dot ? s.big : "", word = /[a-z]/i.test(big);
  $("count").classList.toggle("none", !big);
  if (put($("big"), big)) {
    $("big").classList.toggle("long", big.length > 2 && !word); $("big").classList.toggle("word", word);
    centre($("big"));
    if (scene === "go" && p.scene === "go" && ["stands", "of 5", "of 10", "steps"].includes(s.unit) && +big > 0) { replay($("big"), "pop"); if (s.unit !== "steps") tone([523], 0, .13); }
  }
  put($("unit"), word ? "" : scene === "rest" ? "seconds" : big && !big.endsWith("°") ? s.unit : "");
  put($("clock"), going || scene === "paused" ? "" : dot && s.big ? `${s.big} s` : s.clock);
  $("count").classList.toggle("timed", !!$("clock").textContent);
  $("about").hidden = !(s.about && big && !word);

  const facts = scene === "learn" ? FACTS(s.alone, s.hold, s.chair)[s.step] || [] : [];
  if (facts.join() !== p.facts) $("facts").replaceChildren(...facts.map(f => make("li", LOUD.includes(f) ? "loud" : "", f)));

  // What can be done now: marks only, the same as on Renou's buttons. Where there's time to read, what to say is spelled out
  const ways = JSON.stringify([scene, s.button, s.small, s.commanding, s.wake, s.assisted]);
  if (ways !== p.ways) {
    const pressable = [s.button, ...s.small].filter(b => b && !HELPERS.includes(b[1]) && !(scene === "who" && b[1] !== "end"));    // the two answers are on the cards
    const quoted = (scene === "who" && s.button ? [s.button, s.small[0]] : pressable).map(b => `“${b[0]}”`), named = scene === "idle" || scene === "results";
    put($("how"), !pressable.length ? "" : scene === "idle" ? (s.wake ? "or press" : "") : s.commanding && ["who", "uncover", "learn", "ask", "paused", "rest"].includes(scene) ? "Say " + quoted.join(", ").replace(/, ([^,]*)$/, " or $1") : "");
    $("ways").className = named ? "named" : "";
    $("ways").replaceChildren(...pressable.map(([label, key]) => {
      const li = make("li", key), cap = make("i", "cap " + key);
      cap.append(mark(named || key !== "space" ? key : label === "Pause" ? "pause" : "play"));
      li.append(cap); named ? li.append(scene === "idle" ? "on Renou" : label) : li.setAttribute("aria-label", label);
      return li;
    }));
    const theirs = s.commanding ? s.small.filter(b => HELPERS.includes(b[1])).map(b => `“${b[0]}”`) : [];
    put($("helper"), [s.assisted ? "Assisted" : "", theirs.length ? "Helper: say " + theirs.join(" or ") : ""].filter(Boolean).join(". "));
  }
  if (put($("caption"), caption) || scene !== p.scene || ways !== p.ways) { refit(scene); if (caption !== p.caption) replay($("caption"), "new"); }
  const rows = JSON.stringify(s.rows || []);
  if (rows !== p.rows) {
    $("rows").replaceChildren(...(s.rows || []).map(row));
    $("note").replaceChildren(...((s.rows || []).some(r => r[3]) ? ["Results in bold are worth discussing with your doctor. "] : []), "Measured at home. Not a diagnosis.");
    const day = o => new Date().toLocaleDateString("en-GB", o);
    put($("day"), day({ weekday: "long" }) + "\n" + day({ day: "numeric", month: "long" }));
  }

  if (p.last !== undefined && s.last[0] !== p.last && s.last[2]) { put($("heard"), `“${s.last[2]}”`); replay($("heard"), "show"); }

  const part = s.step + (s.live.stage ?? "") + (["learn", "rest"].includes(scene) ? scene : "");
  if (part !== p.part) demoFrom = performance.now();
  // What the picture shows: a clock, the camera's cover or the person. It fades in when that changes
  if (scene === "who" && p.asks !== s.step) {
    $("who").classList.remove("new", "chosen"); replay($("who"), "new");
    [...$("who").querySelectorAll("p")].forEach((words, i) => put(words.lastElementChild, s.cards[i]));
  }
  $("who").classList.toggle("chosen", scene === "who" && s.picked != null);
  $("who").dataset.picked = s.picked;
  const shows = scene === "idle" ? "clock" : shut ? "cover" : "person";
  if (shows !== p.shows) replay($("view"), "new");
  if (p.scene && p.scene !== scene) {
    reset();
    if (scene === "done") tone([392, 523, 659]);
    if (scene === "setup" && p.scene === "uncover") tone([440, 587]);
    if (scene === "idle") view = panX = null;
  }
  const holds = (s.live.holds || []).length;
  if (scene === "go" && SAME[p.scene] && holds > p.holds) tone([523, 659]);
  before = { scene, caption, shows, rail, ways, rows, part, holds, last: s.last[0], facts: facts.join(), asks: scene === "who" ? s.step : null };
}

function row([label, value, note, discuss, trend], i) {
  const li = make("li", value === "skipped" ? "skipped" : discuss ? "discuss" : "");
  li.style.animationDelay = i * 90 + "ms";
  li.append(make("span", "", label), make("b", "", value));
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
  if (xs.length) { const to = (Math.min(...xs) + Math.max(...xs)) / 2; if (panX === null) panX = to; if (Math.abs(to - panX) > .06) panX += (to - panX) * (1 - Math.exp(-tick / .7)); }
  const wide = k * s.aspect;
  return wide <= w ? (w - wide) / 2 : clamp(w / 2 - (panX ?? s.aspect / 2) * k, w - wide, 0);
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
  const behind = s.scene === "go" && parts.some(p => { if (!seen(p)) return false; const [x, y] = at(p); return x + v.left > r.left - gap && x + v.left < r.right + gap && y + v.top < r.bottom + gap; });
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
  if (s.guide_y != null) kneeLine(g, w, at([0, s.guide_y])[1]);
}

const dark = scene => ["ready", "go", "done", "paused"].includes(scene);
// The coach shows the movement large while it's explained, then from inside the dial until there's something to measure
const coaching = s => ["setup", "place"].includes(s.scene) || (s.scene === "go" && (s.step === "reach" ? s.live.sub !== "reach" : s.step === "turn" && s.live.angle === undefined));

let last = 0;
function frame(now) {
  requestAnimationFrame(frame);
  tick = Math.min((now - last) / 1000, .1); last = now;
  if (!S) return;
  const scene = S.scene, bare = scene === "idle" || root.classList.contains("shut") || scene === "results", coach = (g, w, h, name, small) => drawDemo(g, w, h, name, Math.max(now - demoFrom, 0) / 1000, S.live.stage || 0, dark(scene) ? ON_DARK : ON_LIGHT, css("--line"), small, S.hold);
  if (scene === "idle") { const [g, w, h] = sized($("view")); drawClock(g, w, h); }
  if (scene !== "idle" && scene !== "results") suitButtons();
  if (scene === "who") for (const [id, two] of [["me", false], ["us", true]]) { const [g, w, h] = sized($(id)); (S.step === "support" ? drawSupport : drawWho)(g, w, h, two, now / 1000, css("--line"), S.chair); }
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
});
addEventListener("resize", () => { refit(root.dataset.scene); centre($("big")); });
