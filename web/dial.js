// The dial: one instrument for everything Renou counts, times or measures. The outer ring is always how far through they are.
"use strict";
const TOP = -Math.PI / 2, TURN = Math.PI * 2;
const css = name => getComputedStyle(root).getPropertyValue(name).trim();

// Values glide to where they're going, so the needle never jumps. `reset` starts them afresh
let gliding = {}, tick = 0;
const reset = () => { gliding = {}; };
function glide(key, to, seconds = .12) {
  if (gliding[key] === undefined) gliding[key] = to;
  return gliding[key] += (to - gliding[key]) * (1 - Math.exp(-tick / seconds));
}

function arc(g, x, y, r, from, to, wide, colour) {
  if (Math.abs(to - from) < .002) return;
  g.lineCap = "butt"; g.lineWidth = wide; g.strokeStyle = colour;
  g.beginPath(); g.arc(x, y, r, from, to, to < from); g.stroke();
}
function foot(g, x, y, s, left, colour, up) {
  g.save(); g.translate(x, y); g.scale(left ? -s : s, s); g.beginPath();
  g.moveTo(-.16, .42); g.bezierCurveTo(-.2, .15, -.24, 0, -.2, -.25); g.bezierCurveTo(-.17, -.5, .12, -.55, .19, -.28);
  g.bezierCurveTo(.24, -.05, .12, .12, .14, .4); g.bezierCurveTo(.12, .56, -.14, .56, -.16, .42);
  if (up) { g.lineWidth = .035; g.strokeStyle = colour; g.stroke(); } else { g.fillStyle = colour; g.fill(); }
  g.restore();
}

// `coach` draws the coach inside the circle; it's what's shown until there's something to measure
function drawDial(g, w, s, coach) {
  const rem = w / 20, c = w / 2, R = c - rem * .5, ink = css("--ink"), line = css("--track"), panel = css("--panel"), L = s.live, go = s.scene === "go";
  const time = s.scene === "setup" ? L.still : s.scene === "done" && s.complete ? 1 : ["go", "done", "rest", "ask"].includes(s.scene) ? s.progress : null;
  arc(g, c, c, R, 0, TURN, rem * .22, line);
  if (time != null) arc(g, c, c, R, TOP, TOP + TURN * glide("time", clamp(time)), rem * .6, s.scene === "done" && s.complete ? css("--sign") : ink);

  if (coach) {
    g.save(); g.beginPath(); g.arc(c, c, R - rem * 1.1, 0, TURN); g.clip();
    g.fillStyle = panel; g.fillRect(0, 0, w, w); coach(); g.restore();
    return;
  }
  if (s.scene === "paused") {
    for (const x of [-1, 1]) { g.fillStyle = ink; g.fillRect(c + x * rem * 1.35 - rem * .55, c - rem * 2.6, rem * 1.1, rem * 5.2); }
    return;
  }
  if (s.scene === "done" && !s.big && s.complete) {                                      // nothing to count, so just: that's done
    const z = rem * 3.2, p = [[-1, .05], [-.3, .75], [1, -.65]].map(([x, y]) => [c + x * z, c + y * z]);
    g.strokeStyle = ink; g.lineWidth = rem * .55; g.lineJoin = "miter"; g.lineCap = "butt"; g.beginPath(); g.moveTo(...p[0]); g.lineTo(...p[1]); g.lineTo(...p[2]); g.stroke();
    return;
  }
  if (!go) return;
  const r = R - rem * 1.75, wide = rem * 1.2;
  if (L.rise !== undefined || s.step === "reach" || s.step === "tug") {     // along a scale, open at the bottom
    const a = Math.PI * .75, span = Math.PI * 1.5, at = v => a + span * clamp(v);
    const v = L.rise ?? (s.step === "reach" ? L.now || 0 : (L.from_chair || 0) / 5.7), goal = L.rise !== undefined ? L.goal : s.step === "reach" ? L.best : 3 / 5.7;
    arc(g, c, c, r, a, a + span, wide, line); arc(g, c, c, r, a, at(glide("scale", v, .07)), wide, ink);
    if (goal) { const t = at(goal), cut = rem * .32 / r; arc(g, c, c, r, t - cut / 2, t + cut / 2, wide * 1.1, css("--bg")); }   // a notch, so it shows on the empty part and the full part
  } else if (s.step === "arm_raise") {                                    // each arm climbs its own side
    for (const side of ["left", "right"]) {
      const out = (side === "left") === s.mirror ? 1 : -1, a = v => Math.PI / 2 + out * (.06 + (Math.PI - .12) * clamp(v / 180));
      arc(g, c, c, r, a(0), a(180), wide, line); arc(g, c, c, r, a(0), a(glide(side, L[side] || 0, .07)), wide, ink);
    }
  } else if (L.shift !== undefined) {                                     // a step to either side, from the top, notch where it counts
    const m = s.mirror ? -1 : 1, a = v => TOP + m * v * Math.PI * .75, cut = rem * .16 / r;
    arc(g, c, c, r, a(-1), a(1), wide, line); arc(g, c, c, r, TOP, a(glide("shift", L.shift, .07)), wide, ink);
    for (const v of [-.5, .5]) arc(g, c, c, r, a(v) - cut, a(v) + cut, wide * 1.1, css("--bg"));
  } else if (s.step === "turn") {
    const v = glide("turn", (L.angle || 0) * Math.PI / 180, .07);
    arc(g, c, c, r, 0, TURN, wide, line); arc(g, c, c, r, TOP, TOP + (L.side === "right" ? v : -v), wide, ink);
  } else if (s.step === "balance" && L.stage !== undefined) {
    if (L.sub === "hold" && L.sway) {                                     // a quiet ring round the seconds, that leans as they do
      const q = Math.hypot(...L.sway), f = Math.min(q, 1) / (q || 1), m = s.mirror ? -1 : 1, room = rem * 1.5;
      g.strokeStyle = line; g.lineWidth = rem * .5; g.beginPath(); g.arc(c + glide("x", m * L.sway[0] * f) * room, c + glide("y", L.sway[1] * f) * room, r - rem * 1.3, 0, TURN); g.stroke();
    } else {                                                              // the stance, seen from above
      const z = rem * 7, d = [[-.21, 0, .21, 0], [-.21, .2, .21, -.2], [0, .5, 0, -.5], [-.24, 0, .24, 0]][L.stage], k = L.stage === 2 ? .8 : 1;
      foot(g, c + d[0] * z, c + d[1] * z * k, z * k, false, ink, L.stage === 3); foot(g, c + d[2] * z, c + d[3] * z * k, z * k, true, ink);
    }
  }
}

// The same circle when nothing's on: a clock
function drawClock(g, w, h) {
  const c = w * .71, y = h / 2, R = Math.min(w, h) * .345, ink = css("--ink"), soft = css("--soft"), now = new Date();
  g.fillStyle = css("--panel"); g.beginPath(); g.arc(c, y, R * 1.12, 0, TURN); g.fill();
  const spoke = (turn, from, to, wide, colour) => { const a = TOP + turn * TURN; g.strokeStyle = colour; g.lineWidth = wide; g.lineCap = "butt"; g.beginPath(); g.moveTo(c + Math.cos(a) * from, y + Math.sin(a) * from); g.lineTo(c + Math.cos(a) * to, y + Math.sin(a) * to); g.stroke(); };
  for (let i = 0; i < 60; i++) i % 5 ? spoke(i / 60, R * .97, R, R * .008, soft) : spoke(i / 60, R * .9, R, R * .022, ink);
  const m = now.getMinutes() + now.getSeconds() / 60;
  spoke((now.getHours() % 12 + m / 60) / 12, -R * .12, R * .54, R * .05, ink); spoke(m / 60, -R * .12, R * .84, R * .034, ink);
  g.fillStyle = ink; g.beginPath(); g.arc(c, y, R * .055, 0, TURN); g.fill();
}
