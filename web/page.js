// The TV. Draws whatever state the Python side sends. No measuring or deciding happens here, and nothing can be clicked.
"use strict";
let S = null, picture = null, before = {}, demoFrom = 0, view = null, inTheWay = false;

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
const put = (el, text) => { if (el.textContent !== text) { el.textContent = text; return true; } };
const replay = (el, name) => { el.classList.remove(name); void el.offsetWidth; el.classList.add(name); };
// The largest size that keeps the instruction clear of the list of commands
function fit(el, on) {
  const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
  el.style.fontSize = "";
  if (on) for (const size of [3.2, 2.7, 2.4, 2.1, 1.9]) { el.style.fontSize = size + "rem"; if (el.offsetHeight <= 6.4 * rem) break; }
}
const TITLES = { idle: () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"; }, paused: () => "Paused" };
const FACTS = {
  chair_stand: ["30 seconds", "In your chair", "As many as you can"], five_stand: ["Five times", "In your chair", "As quickly as feels safe"],
  tug: ["One time", "Helper beside you", "Your normal pace"], arm_raise: ["One time", "Sitting or standing"],
  balance: ["Four ways to stand", "10 seconds each", "Helper beside you"], turn: ["Once each way", "Helper beside you", "No hurry"],
  reach: ["Three tries", "Helper beside you", "Feet stay still"], step_test: ["2 minutes", "Rest any time", "Hold on if you need to"],
  dual_task: ["Twice, 30 seconds each", "Your own pace"] };
const SAME = { go: 1, done: 1 };

function words(s) {
  const p = before, scene = s.scene;
  root.dataset.scene = scene; root.dataset.step = s.step;
  // The coach's corner is bottom right, unless that's where the person is
  if (s.kp && seen(s.kp[23])) { const x = s.kp[23][0] / s.aspect, at = s.mirror ? 1 - x : x; inTheWay = at > (inTheWay ? .5 : .64); }
  const demoing = ["learn", "rest"].includes(scene);
  const alone = scene === "done" || scene === "paused" || scene === "ready" || (scene === "go" && !needsCoach(s));
  root.className = [demoing ? "" : "live", alone ? "alone" : "", scene === "uncover" || scene === "cover" || (scene === "paused" && s.why_paused === "covered") ? "shut" : "", inTheWay ? "swap" : ""].join(" ").trim();
  document.querySelector("#lens .eye").classList.toggle("open", !s.covered);
  put($("title"), (TITLES[scene] || (() => s.title))());
  let caption = s.caption;
  if (scene === "idle") caption = s.wake ? `Say “${s.wake}”` : "Press the button";
  if (scene === "setup" && s.hint) caption = s.hint;        // one thing at a time: what to fix, or "hold still"
  if (scene === "paused") caption = s.why_paused === "covered" ? "The camera is covered. Uncover it to start this part again." : "Take your time. This part will start again from the top.";
  if (put($("caption"), caption)) { fit($("caption"), !["idle", "results"].includes(scene)); replay($("caption"), "new"); }
  put($("hint"), scene === "idle" ? "A few gentle movements, to see how you’re doing." : scene === "go" ? s.hint : "");
  put($("camera").lastElementChild, s.covered ? "Camera covered" : "Camera on");
  $("camera").classList.toggle("on", !s.covered);
  put($("clock"), s.clock);
  $("clock").classList.toggle("soon", scene === "go" && s.step !== "five_stand" && s.progress > 0 && parseInt(s.clock) <= 5 && !s.clock.includes(":"));
  put($("tag"), s.legs && scene === "go" ? "Legs in view" : "");

  const rail = JSON.stringify(s.rail), at = s.rail.findIndex(r => r[1] === "now");
  if (rail !== p.rail) $("rail").replaceChildren(...s.rail.map(([name, state]) => make("li", state, `${name}: ${state}`)));
  put($("where"), at < 0 ? "" : `${scene === "rest" ? "Next is" : "Exercise"} ${at + 1} of ${s.rail.length}`);

  const counting = ["go", "done", "rest"].includes(scene), big = counting ? s.big : "";
  const bar = scene === "setup" ? s.live.still : counting ? s.progress : null;
  $("count").classList.toggle("none", !big);
  $("bar").classList.toggle("none", bar == null);
  $("bar").firstElementChild.style.transform = `scaleX(${clamp(bar || 0)})`;
  if (put($("big"), big)) {
    $("big").classList.toggle("long", big.length > 2);
    if (scene === "go" && p.scene === "go" && ["stands", "of 5", "steps"].includes(s.unit) && +big > 0) { replay($("big"), "pop"); if (s.unit !== "steps") tone([523], 0, .13); }
  }
  put($("unit"), scene === "rest" ? "seconds" : big && !big.endsWith("°") ? s.unit : "");
  $("about").hidden = !(s.about && big);

  const checks = JSON.stringify((scene === "setup" && s.live.checks) || []);
  if (checks !== p.checks) $("checks").replaceChildren(...JSON.parse(checks).map(([name, ok]) => make("li", ok ? "ok" : "", name)));

  const facts = scene === "learn" || scene === "place" ? FACTS[s.step] || [] : [];
  if (facts.join() !== p.facts) $("facts").replaceChildren(...facts.map(f => make("li", f.startsWith("Helper") ? "loud" : "", f)));

  // What can be done now. The word is what to say; the mark is on the button to press
  const ways = JSON.stringify([scene, s.button, s.small, s.commanding, s.wake]);
  if (ways !== p.ways) {
    const pressable = [s.button, ...s.small].filter(b => b && b[1] !== "foot");
    put($("how"), !pressable.length ? "" : scene === "idle" ? (s.wake ? "or press" : "") : s.commanding ? "Say or press" : "Press");
    $("ways").replaceChildren(...pressable.map(([label, key]) => { const li = make("li"), cap = make("i", "cap " + key); cap.append(mark(key)); li.append(cap, scene === "idle" ? "on Renou" : label); return li; }));
    if (s.commanding && s.small.some(b => b[1] === "foot")) $("ways").append(make("li", "voice", "Helper: say “Foot moved”"));
  }
  const rows = JSON.stringify(s.rows || []);
  if (rows !== p.rows) {
    $("rows").replaceChildren(...(s.rows || []).map(row));
    $("note").replaceChildren(...((s.rows || []).some(r => r[3]) ? [make("i"), "Worth discussing with your doctor. "] : []), "These are at-home measurements, not a diagnosis.");
  }

  if (p.last !== undefined && s.last[0] !== p.last && s.last[2]) { put($("heard"), `“${s.last[2]}”`); replay($("heard"), "show"); }

  const part = s.step + (s.live.stage ?? "") + (demoing ? scene : "");
  if (part !== p.part) demoFrom = performance.now();
  if (p.scene && p.scene !== scene) {
    if (scene === "go" && s.since_go < .5 && !["balance", "turn", "reach"].includes(s.step)) { put($("flash"), "Go!"); replay($("flash"), "show"); }
    if (scene === "done") tone([392, 523, 659]);
    if (scene === "setup" && p.scene === "uncover") tone([440, 587]);
    if (scene === "idle") view = null;
  }
  const holds = (s.live.holds || []).length;
  if (scene === "go" && SAME[p.scene] && holds > p.holds) tone([523, 659]);
  before = { scene, rail, checks, ways, rows, part, holds, last: s.last[0], facts: facts.join() };
}
// Some tests change what they ask for half-way, so the coach stays in the corner until it's under way
const needsCoach = s => s.step === "reach" ? s.live.sub !== "reach" : s.step === "balance" ? s.live.sub !== "hold" : s.step === "turn" && s.live.angle === undefined;

function row([label, value, note, discuss, trend], i) {
  const li = make("li", value === "skipped" ? "skipped" : discuss ? "discuss" : "");
  li.style.animationDelay = i * 90 + "ms";
  li.append(make("i"), make("span", "", label), make("b", "", value));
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
const BONES = [[11, 12], [23, 24], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 25], [25, 27], [24, 26], [26, 28], [27, 31], [28, 32]];

function drawView(s) {
  const [g, w, h] = sized($("view")), flip = x => s.mirror ? s.aspect - x : x;
  if (!picture) { if (s.kp) drawBody(g, w, h, s, flip); return; }
  // Fill the stage if that only trims a sliver; otherwise show the whole picture
  const small = Math.min(w / s.aspect, h), large = Math.max(w / s.aspect, h), k = large / small < 1.1 ? large : small, ox = (w - k * s.aspect) / 2, oy = (h - k) / 2;
  g.save();
  if (s.mirror) { g.translate(w, 0); g.scale(-1, 1); }
  g.drawImage(picture, ox, oy, k * s.aspect, k);
  g.restore();
  if (!s.kp) return;
  const at = p => [ox + flip(p[0]) * k, oy + p[1] * k], T = torso(s.kp) * k || 100;
  g.lineCap = "round";
  for (const [colour, wide] of [["rgba(27,76,85,.6)", .1], ["#ffffff", .055]]) {
    g.strokeStyle = colour; g.lineWidth = Math.max(T * wide, 3);
    for (const [a, b] of BONES) if (seen(s.kp[a]) && seen(s.kp[b])) { g.beginPath(); g.moveTo(...at(s.kp[a])); g.lineTo(...at(s.kp[b])); g.stroke(); }
  }
  g.fillStyle = "#f4863f";
  for (const i of new Set(BONES.flat())) if (seen(s.kp[i])) { g.beginPath(); g.arc(...at(s.kp[i]), Math.max(T * .055, 4), 0, 7); g.fill(); }
  if (s.guide_y != null) kneeLine(g, w, oy + s.guide_y * k);
}
const torso = kp => Math.hypot((kp[11][0] + kp[12][0] - kp[23][0] - kp[24][0]) / 2, (kp[11][1] + kp[12][1] - kp[23][1] - kp[24][1]) / 2);
function kneeLine(g, w, y) {
  g.strokeStyle = "#ffaf7a"; g.lineWidth = 6; g.setLineDash([22, 16]); g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); g.setLineDash([]);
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
  const k = h / (view.low - view.top), at = p => [w / 2 + (p[0] - view.x) * k, (p[1] - view.top) * k];
  if (legs) { g.fillStyle = "rgba(0,0,0,.14)"; g.beginPath(); g.ellipse(at(j.hip)[0], h - .16 * j.torso * k, .75 * j.torso * k, .1 * j.torso * k, 0, 0, 7); g.fill(); }
  // Legs out of view: carry the body on past the bottom edge, as a picture cropped at the hips would
  if (!legs) j.K = j.H.map(p => p && [p[0], view.low + j.torso, 0]);
  wear(...YOU);
  paint(g, j, at, j.torso * k / .30);
  if (s.guide_y != null) kneeLine(g, w, at([0, s.guide_y])[1]);
}

// ---- the small gauge under the counter: what Renou is measuring, as it measures it
const css = name => getComputedStyle(root).getPropertyValue(name).trim();
function foot(g, x, y, s, left, colour, turn = 0) {
  g.save(); g.translate(x, y); g.rotate(turn); g.scale(left ? -s : s, s); g.fillStyle = colour; g.beginPath();
  g.moveTo(-.16, .42); g.bezierCurveTo(-.2, .15, -.24, 0, -.2, -.25); g.bezierCurveTo(-.17, -.5, .12, -.55, .19, -.28);
  g.bezierCurveTo(.24, -.05, .12, .12, .14, .4); g.bezierCurveTo(.12, .56, -.14, .56, -.16, .42); g.fill(); g.restore();
}
function drawGauge(s) {
  const [g, w, h] = sized($("gauge"));
  if (s.scene !== "go" || h < 40) return;
  const L = s.live, line = css("--line"), hot = css("--hot"), good = css("--good"), ink = css("--ink"), rem = w / 20;
  const label = (t, x, y, align = "center", size = 1.75) => { g.fillStyle = ink; g.font = `600 ${size * rem}px "Hiragino Sans", system-ui`; g.textAlign = align; g.textBaseline = "middle"; g.fillText(t, x, y); };
  const bar = (x0, x1, y, t, colour) => { g.lineCap = "round"; g.lineWidth = t; g.strokeStyle = colour; g.beginPath(); g.moveTo(x0, y); g.lineTo(x1, y); g.stroke(); };
  if (L.rise !== undefined) {                       // how far up they are, and how far counts
    const y = h * .62, a = rem, b = w - rem, u = clamp(L.rise);
    bar(a, b, y, rem * 1.3, line); if (u > .01) bar(a, a + (b - a) * u, y, rem * 1.3, L.reached ? good : hot);
    const m = a + (b - a) * L.goal; g.fillStyle = ink; g.fillRect(m - rem * .12, y - rem * 1.2, rem * .24, rem * 2.4);
    label("Sitting", a - rem * .5, y - rem * 2.3, "left"); label("Standing", b + rem * .5, y - rem * 2.3, "right");
  } else if (s.step === "arm_raise") {
    const r = Math.min(w * .36, h * .43), cy = h / 2;
    for (const side of ["left", "right"]) {
      // Laid out like the picture: in a mirror, the person's right is on the right
      const out = (side === "left") === s.mirror ? -1 : 1, a = v => Math.PI / 2 - out * v * Math.PI / 180, cx = w / 2 + out * rem * 1.1;
      const arc = (v, c) => { g.strokeStyle = c; g.lineWidth = rem * 1.1; g.lineCap = "round"; g.beginPath(); g.arc(cx, cy, r, Math.PI / 2, a(v), out > 0); g.stroke(); };
      arc(178, line); if (L[side] > 1) arc(L[side], hot);
      label(side === "left" ? "L" : "R", cx + out * r * .42, cy, "center", 2.2);
    }
  } else if (s.step === "balance") {
    if (L.stage === undefined) return;
    if (L.sub === "hold" && L.sway) {               // keep the dot inside the circle
      const r = Math.min(h * .4, w * .3), q = Math.hypot(...L.sway), f = Math.min(q, 1.05) / (q || 1), m = s.mirror ? -1 : 1;
      g.lineWidth = rem * .5; g.strokeStyle = q > .7 ? hot : line; g.beginPath(); g.arc(w / 2, h / 2, r, 0, 7); g.stroke();
      g.fillStyle = q > .7 ? hot : good; g.beginPath(); g.arc(w / 2 + m * L.sway[0] * f * r, h / 2 + L.sway[1] * f * r, rem * 1.1, 0, 7); g.fill();
    } else {                                        // the stance, seen from above
      const z = Math.min(h * .52, rem * 6.4), c = w / 2, y = h * .5, d = [[-.21, 0, .21, 0], [-.21, .2, .21, -.2], [0, .5, 0, -.5], [-.24, 0, .24, 0]][L.stage], k = L.stage === 2 ? .8 : 1;
      foot(g, c + d[0] * z, y + d[1] * z * k, z * k, false, L.stage === 3 ? line : ink); foot(g, c + d[2] * z, y + d[3] * z * k, z * k, true, ink);
      if (L.stage === 3) { label("Up", c - z * .75, y, "right", 1.75); }
    }
  } else if (s.step === "turn") {
    const r = Math.min(h * .38, w * .3), v = (L.angle || 0) * Math.PI / 180, ccw = L.side !== "right", a0 = -Math.PI / 2;
    g.lineWidth = rem * 1.1; g.strokeStyle = line; g.beginPath(); g.arc(w / 2, h / 2, r, 0, 7); g.stroke();
    if (v > .05) { g.lineCap = "round"; g.strokeStyle = hot; g.beginPath(); g.arc(w / 2, h / 2, r, a0, a0 + (ccw ? -v : v), ccw); g.stroke(); }
    label(L.side === "right" ? "Right" : "Left", w / 2, h / 2);
  } else if (s.step === "reach") {
    const y = h * .5, a = rem, b = w - rem, at = v => a + (b - a) * clamp(v / 1);
    bar(a, b, y, rem * 1.3, line); if (L.now > .01) bar(a, at(L.now), y, rem * 1.3, hot);
    if (L.best) { g.fillStyle = ink; g.fillRect(at(L.best) - rem * .12, y - rem * 1.2, rem * .24, rem * 2.4); }
    label(L.best ? "Furthest so far" : "Reach along here", a - rem * .5, y - rem * 2.3, "left");
    for (let i = 0; i < 3; i++) { g.fillStyle = i < (L.tries || []).length ? good : line; g.beginPath(); g.arc(a + i * rem * 1.9, y + rem * 2.4, rem * .55, 0, 7); g.fill(); }
  } else if (s.step === "tug") {
    const y = h * .55, a = rem * 1.2, b = w - rem * 1.2, v = L.from_chair == null ? null : clamp(L.from_chair / 5.7);
    bar(a, b, y, rem * .5, line); label("Chair", a - rem * .7, y - rem * 1.9, "left"); label("Line", b + rem * .7, y - rem * 1.9, "right");
    if (v != null) { g.fillStyle = L.away ? good : hot; g.beginPath(); g.arc(a + (b - a) * v, y, rem * 1.05, 0, 7); g.fill(); } else label("Out of view, that's fine", w / 2, y + rem * 2.2, "center", 1.75);
  }
}

function frame(now) {
  requestAnimationFrame(frame);
  if (!S) return;
  if (!["idle", "learn", "uncover", "cover", "results", "rest"].includes(S.scene)) drawView(S);
  if (!root.classList.contains("alone") && !["idle", "uncover", "cover", "results"].includes(S.scene)) {
    const [g, w, h] = sized($("demo")), name = S.scene === "rest" ? S.next : S.step;
    drawDemo(g, w, h, name, (now - demoFrom) / 1000, S.live.stage || 0);
  }
  drawGauge(S);
}
requestAnimationFrame(frame);

listen("stream", (s, bitmap) => {
  if (picture) picture.close();
  picture = bitmap || null; S = s;
  $("gone").hidden = !!s;
  if (s) words(s);
});
addEventListener("resize", () => fit($("caption"), !["idle", "results"].includes(root.dataset.scene)));
