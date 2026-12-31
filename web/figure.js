// The coach who shows each movement, and the same body drawn from tracked joints.
// Joints are [x, y, z]: x across, y up, z towards the viewer. A standing person is 1 tall.
"use strict";

// Flat grays. The coach is dark on light screens and light on dark ones; the person is always the mid tone's opposite
let TOP_, SLEEVE, TOP_FAR, LEGS, LEGS_FAR, SKIN, SKIN_FAR, BACK, SHOE, SHOE_FAR, WOOD, WOOD_DARK, HEAD;
const THIGH = .245, SHANK = .235, ARM = .165, FORE = .155;
const mix = (a, b, u) => a.map((v, i) => v + (b[i] - v) * u);
const clamp = (v, a = 0, b = 1) => Math.min(Math.max(v, a), b);
const ease = u => { u = clamp(u); return u * u * (3 - 2 * u); };
const add = (a, b) => a.map((v, i) => v + b[i]);

// Where a knee goes, given hip and ankle: bends in the y-z plane, forwards
function knee(hip, ankle) {
  const dy = ankle[1] - hip[1], dz = ankle[2] - hip[2];
  const d = Math.min(Math.hypot(dy, dz), THIGH + SHANK - .0005) || .001;
  const a = (THIGH ** 2 - SHANK ** 2 + d * d) / (2 * d), h = Math.sqrt(Math.max(THIGH ** 2 - a * a, 0));
  const uy = dy / d, uz = dz / d;
  return [(hip[0] + ankle[0]) / 2, hip[1] + uy * a + uz * h, hip[2] + uz * a - uy * h];
}

// A body from a few choices. Everything has a relaxed standing default.
function body({ hip = [0, .525, 0], lean = 0, side = 0, feet, arms = "down", yaw = 0, raise = [8, 8], reach = 0 } = {}) {
  const up = [Math.sin(side), Math.cos(side) * Math.cos(lean), Math.sin(lean)];
  const at = h => add(hip, up.map(v => v * h));
  const chest = at(.30), head = add(at(.435), [0, 0, .015 + Math.sin(lean) * .02]);
  feet = feet || [[.062, .04, 0], [-.062, .04, 0]];
  const j = { head, hip, chest, S: [], E: [], W: [], H: [], K: [], A: [], T: [] };
  [1, -1].forEach((s, i) => {
    const S = add(chest, [s * .098, 0, 0]), H = add(hip, [s * .052, 0, 0]), A = feet[i];
    let E, W;
    if (arms === "crossed") {
      E = add(S, [s * .03, -.135, .075]);
      W = add(chest, [-s * .055, -.045 - i * .03, .125]);
    } else if (arms === "swing") {
      const a = reach * s;
      E = add(S, [s * .02, -ARM * Math.cos(a), ARM * Math.sin(a)]);
      W = add(E, [0, -FORE * Math.cos(a + .35), FORE * Math.sin(a + .35)]);
    } else if (arms === "reach" && i === 0) {
      E = add(S, [0, -.005, ARM]); W = add(E, [0, .005, FORE + .02]);
    } else {
      const a = (raise[i] || 0) * Math.PI / 180, b = a + .06;
      E = add(S, [s * ARM * Math.sin(a), -ARM * Math.cos(a), 0]);
      W = add(E, [s * FORE * Math.sin(b), -FORE * Math.cos(b), .015]);
    }
    j.S.push(S); j.E.push(E); j.W.push(W); j.H.push(H); j.A.push(A);
    j.K.push(A.knee || knee(H, A)); j.T.push(add(A, A.toe || [s * .012, -.015, .10]));
  });
  j.yaw = yaw;
  return j;
}

function turned(j, yaw) {
  const c = Math.cos(yaw), s = Math.sin(yaw), r = p => [p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c];
  const out = { yaw: j.yaw + yaw, head: r(j.head), hip: r(j.hip), chest: r(j.chest) };
  for (const k of "SEWHKAT") out[k] = j[k].map(p => p && r(p));
  return out;
}

// ---- painting
function limb(g, a, b, ra, rb, colour) {
  if (!a || !b) return;
  const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1e-6, nx = -dy / d, ny = dx / d;
  g.fillStyle = colour;
  g.beginPath();
  g.moveTo(a[0] + nx * ra, a[1] + ny * ra); g.lineTo(b[0] + nx * rb, b[1] + ny * rb);
  g.lineTo(b[0] - nx * rb, b[1] - ny * rb); g.lineTo(a[0] - nx * ra, a[1] - ny * ra); g.fill();
  for (const [p, r] of [[a, ra], [b, rb]]) { g.beginPath(); g.arc(p[0], p[1], r, 0, 7); g.fill(); }
}

// [top, near sleeve, far sleeve, legs, far leg, forearm, far forearm, back of the head, shoes, far shoe, chair, chair legs, head]
const wear = tones => { [TOP_, SLEEVE, TOP_FAR, LEGS, LEGS_FAR, SKIN, SKIN_FAR, BACK, SHOE, SHOE_FAR, WOOD, WOOD_DARK, HEAD] = tones; };
// What's doing the work stands out the most: the arms, or the legs. Everything is at least 3 to 1 against its window
const WORKS = {
  light: { legs: ["#837871", "#564c47", "#564c47", "#3f3734", "#564c47", "#564c47", "#564c47", "#564c47", "#3f3734", "#564c47", "#998e87", "#998e87", "#837871"],
           arms: ["#837871", "#3f3734", "#564c47", "#837871", "#837871", "#3f3734", "#564c47", "#564c47", "#564c47", "#564c47", "#998e87", "#998e87", "#837871"] },
  dark: { legs: ["#b0a59e", "#ddd5cf", "#c7bdb6", "#ffffff", "#ddd5cf", "#ddd5cf", "#c7bdb6", "#ddd5cf", "#ffffff", "#ddd5cf", "#b0a59e", "#b0a59e", "#c7bdb6"],
          arms: ["#b0a59e", "#ffffff", "#ddd5cf", "#b0a59e", "#b0a59e", "#ffffff", "#ddd5cf", "#ddd5cf", "#c7bdb6", "#c7bdb6", "#b0a59e", "#b0a59e", "#c7bdb6"] } };
const BY_ARMS = ["arm_raise", "reach", "meet", "fit_arms"];
const FRIEND = ["#998e87", "#837871", "#837871", "#837871", "#6c625b", "#998e87", "#998e87", "#837871", "#564c47", "#6c625b", "#c7bdb6", "#b0a59e", "#998e87"],
      PERSON = ["#564c47", "#6c625b", "#6c625b", "#998e87", "#837871", "#f4ede8", "#ddd5cf", "#ddd5cf", "#3f3734", "#564c47", "#b0a59e", "#998e87", "#f4ede8"];   // drawn when there's no video
// `put` turns a joint into canvas pixels, `u` is pixels per body height
function paint(g, j, put, u) {
  const P = {}, z = {};
  for (const k of "SEWHKAT") { P[k] = j[k].map(p => p && put(p)); z[k] = j[k].map(p => p ? p[2] : 0); }
  const nearer = z.S[0] + z.H[0] >= z.S[1] + z.H[1] ? 0 : 1, order = [1 - nearer, nearer];
  const apart = Math.abs(z.S[0] - z.S[1]) > .05;
  const leg = (i, far) => {
    // from the heel, a little behind the ankle
    limb(g, P.A[i] && [P.A[i][0] - .2 * (P.T[i][0] - P.A[i][0]), P.A[i][1] + .012 * u], P.T[i], .026 * u, .02 * u, far ? SHOE_FAR : SHOE);
    limb(g, P.K[i], P.A[i], .038 * u, .025 * u, far ? LEGS_FAR : LEGS);
    limb(g, P.H[i], P.K[i], .054 * u, .04 * u, far ? LEGS_FAR : LEGS);
  };
  const arm = (i, far) => {
    limb(g, P.E[i], P.W[i], .024 * u, .019 * u, far ? SKIN_FAR : SKIN);
    if (P.W[i]) limb(g, P.W[i], P.W[i], .025 * u, .025 * u, far ? SKIN_FAR : SKIN);
    limb(g, P.S[i], P.E[i], .037 * u, .031 * u, far ? TOP_FAR : SLEEVE);
  };
  const inFront = i => z.W[i] >= z.S[i] - .02;
  if (apart || !inFront(order[0])) arm(order[0], true);
  if (!apart && !inFront(order[1])) arm(order[1], true);
  const facingAway = Math.cos(j.yaw) < -.2;
  const legOrder = z.K[0] > z.K[1] ? [1, 0] : [0, 1];
  (apart ? order : legOrder).forEach((i, n) => leg(i, n === 0 && (apart || Math.abs(z.K[0] - z.K[1]) > .05)));
  // trunk: shoulders, waist and hem as one curve
  const hem = put(j.hip), chest = put(j.chest);
  const [a, b] = P.S, [c, d] = P.H;
  // head and neck
  const h = put(j.head), r = .062 * u, s = Math.sin(j.yaw), k = Math.cos(j.yaw);
  limb(g, [chest[0], chest[1] - .01 * u], [h[0] - s * .012 * u, h[1] + .02 * u], .03 * u, .025 * u, HEAD);
  if (a && b && c && d) {
    g.fillStyle = g.strokeStyle = TOP_; g.lineJoin = "round"; g.lineWidth = .074 * u;
    const low = p => [p[0] + (hem[0] - chest[0]) * -.04, p[1] + (hem[1] - chest[1]) * -.04], waist = (p, q) => [(p[0] + q[0]) / 2 + (chest[0] + hem[0] - p[0] - q[0]) * .07, (p[1] + q[1]) / 2];
    const [e, f] = [low(d), low(c)], up = [chest[0], chest[1] - .012 * u];
    g.beginPath(); g.moveTo(...a); g.quadraticCurveTo(...up, ...b); g.quadraticCurveTo(...waist(b, e), ...e); g.lineTo(...f); g.quadraticCurveTo(...waist(f, a), ...a); g.closePath(); g.fill(); g.stroke();
  }
  // A plain head, like an artist's mannequin. A nose says which way it's facing; the back of it is darker
  const wide = r * (.88 + .1 * Math.abs(s)), tall = r * 1.14;
  g.fillStyle = facingAway ? BACK : HEAD; g.beginPath(); g.ellipse(h[0], h[1], wide, tall, 0, 0, 7); g.fill();
  if (Math.abs(s) > .5) { g.beginPath(); g.arc(h[0] + Math.sign(s) * wide * .97, h[1] + .16 * r, r * .17, 0, 7); g.fill(); }
  if (!apart) order.forEach(i => inFront(i) && arm(i, false)); else arm(order[1], false);
}

function chair(g, put, u, yaw) {
  const c = Math.cos(yaw), s = Math.sin(yaw), r = (x, y, z) => put([x * c + z * s, y, -x * s + z * c]);
  const slab = (pts, col) => { g.fillStyle = g.strokeStyle = col; g.lineJoin = "round"; g.lineWidth = .014 * u;
    g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.closePath(); g.fill(); g.stroke(); };
  const back = -.40, front = -.10, w = .15, y = .235;
  for (const x of [s > 0 ? w : -w, s > 0 ? -w : w]) for (const z of [back, front]) limb(g, r(x, y, z), r(x, .01, z), .012 * u, .009 * u, WOOD_DARK);
  for (const x of [-w, w]) limb(g, r(x, y, back), r(x, .52, back - .03), .012 * u, .011 * u, WOOD_DARK);
  slab([r(-w, .52, back - .03), r(w, .52, back - .03), r(w, .39, back - .015), r(-w, .39, back - .015)], WOOD);
  slab([r(-w, y, back), r(w, y, back), r(w, y, front), r(-w, y, front)], WOOD);
}

// ---- the demonstrations: time in seconds -> what to draw
const SEAT = -.235;
function sitStand(u, arms = "crossed") {            // 0 seated, 1 standing
  const hipZ = SEAT * (1 - ease(u * 1.05)), hipY = .30 + (.525 - .30) * ease((u - .12) / .88);
  return body({ hip: [0, hipY, hipZ], lean: .62 * Math.sin(Math.PI * clamp(u)) ** 1.2 + .04, arms, raise: [14, 14] });
}
const upDown = (t, period) => { const p = (t / period) % 1; return p < .42 ? ease(p / .42) : p < .5 ? 1 : p < .92 ? 1 - ease((p - .5) / .42) : 0; };
function march(t, rate = .8, lift = .13) {
  const foot = i => { const u = Math.max(Math.sin(2 * Math.PI * rate * t + i * Math.PI), 0), s = i ? -1 : 1;
    const f = [s * .058, .04 + u * lift, u * .03]; f.knee = [s * .06, .285 + u * lift * 1.1, .02 + u * .2]; f.toe = [s * .01, -.02 - u * .02, .09]; return f; };
  return body({ feet: [foot(0), foot(1)], side: .035 * Math.sin(2 * Math.PI * rate * t + Math.PI), arms: "swing", reach: .35 * Math.sin(2 * Math.PI * rate * t) });
}
// Out and back, with a moment's wait at the far end: 0 where they started, 1 there
const there = (t, period) => { const p = (t / period) % 1; return p < .3 ? ease(p / .3) : p < .55 ? 1 : p < .9 ? 1 - ease((p - .55) / .35) : 0; };
// A hand resting on the back of a chair that's to one side of them: x is where the chair's middle is
const BESIDE = .30, holding = (j, up = 0) => { const i = 0; j.W[i] = [BESIDE - .06, .53, -.02]; j.E[i] = [.185, .60 + up / 2, -.05]; return j; };
const STANCE = [
  [[.03, .04, 0], [-.03, .04, 0]], [[.03, .04, .045], [-.03, .04, -.045]],
  [[.004, .04, .07], [-.004, .04, -.07]], [[.012, .04, 0], [-.05, .13, -.05]]];

function demo(name, t, stage = 0, hold = false) {
  const beat = t % 6, up = ease(beat / 1.6) * ease((5.4 - beat) / 1.6);
  switch (name) {
    case "meet": return { j: body({ raise: [8 + 160 * ease((t % 5 - .5) / 1.2) * ease((4.8 - t % 5) / .8), 8] }), yaw: 0, tall: 1 };
    case "sit": return { j: sitStand(1 - ease((t % 5 - .6) / 1.7), "down"), yaw: .85, chair: 1 };
    case "fit_stand": return { j: body({ raise: [14, 14] }), yaw: 0 };
    case "fit_arms": return { j: body({ raise: [14 + 154 * up, 14 + 154 * up] }), yaw: 0, tall: 1 };
    case "fit_sit": return { j: sitStand(1 - ease((t % 5 - .6) / 1.7), "down"), yaw: .85, chair: 1 };
    case "stand": return { j: sitStand(ease((t % 5 - .6) / 1.7), "down"), yaw: .85, chair: 1 };
    case "chair_stand": return { j: sitStand(upDown(t, 3.2)), yaw: .95, chair: 1 };
    case "five_stand": return { j: sitStand(upDown(t, 2.3)), yaw: .95, chair: 1 };
    case "arm_raise": {
      const raise = [8 + 152 * up, 8 + 152 * up];
      if (!hold) return { j: body({ raise }), yaw: 0 };
      return { j: body({ hip: [0, .30, SEAT], raise }), yaw: .35, chair: 1 };
    }
    case "balance": {
      const feet = STANCE[stage].map(f => [...f]);
      const w = Math.sin(t * 1.7) * .012 + Math.sin(t * 2.9) * .006;
      const j = body({ feet, side: w, raise: stage === 3 ? [48 + w * 500, 48 - w * 500] : [22, 22] });
      return { j: hold ? holding(j) : j, yaw: hold ? .3 : .45, beside: hold };
    }
    case "turn": {
      const p = t % 12, a = p < 5 ? -ease((p - .5) / 4) : p < 6.5 ? -1 : ease((p - 7) / 4) - 1;
      const w = (p > .5 && p < 4.5) || (p > 7 && p < 11);
      const s = Math.sin(t * 7) * (w ? .035 : 0);
      return { j: body({ feet: [[.055, .04 + Math.max(s, 0), 0], [-.055, .04 + Math.max(-s, 0), 0]], raise: [14, 14] }), yaw: a * 2 * Math.PI, circle: 1 };
    }
    case "reach": return { j: body({ hip: [0, .52, -.05 * up], lean: .62 * up, arms: "reach", feet: [[.05, .04, 0], [-.05, .04, 0]] }), yaw: 1.35, reach: up };
    case "easy_stand": return { j: sitStand(upDown(t, 5), "down"), yaw: .95, chair: 1 };
    case "heel_raise": {
      const up = .05 * there(t, 3.2), foot = s => { const f = [s * .055, .04 + up, -.01]; f.toe = [s * .012, -.015 - up, .10]; return f; };
      const j = body({ hip: [0, .525 + up, 0], feet: [foot(1), foot(-1)], raise: [12, 12] });
      return { j: hold ? holding(j, up) : j, yaw: hold ? .3 : .6, beside: hold };
    }
    case "side_step": {                             // one foot goes and comes back; the hips go half way
      const n = Math.floor(t / 2.8), way = hold ? -1 : n % 2 ? 1 : -1, u = there(t, 2.8), lift = .035 * Math.sin(Math.PI * u), at = way * .16 * u;
      const feet = [[.055, .04, 0], [-.055, .04, 0]], i = way > 0 ? 0 : 1; feet[i] = [feet[i][0] + at, .04 + lift, 0];
      const j = body({ hip: [at * .55, .525 - .014 * u, 0], feet, raise: [16, 16] });
      return { j: hold ? holding(j) : j, yaw: 0, beside: hold };
    }
    case "back_step": {
      const n = Math.floor(t / 2.8), u = there(t, 2.8), i = n % 2, feet = [[.055, .04, 0], [-.055, .04, 0]];
      feet[i] = [feet[i][0], .04 + .035 * Math.sin(Math.PI * u), -.24 * u];
      const j = body({ hip: [0, .525 - .018 * u, -.12 * u], feet, raise: [12, 12] });
      return { j: hold ? holding(j) : j, yaw: hold ? .8 : 1.1, beside: hold };
    }
    case "short_march": { const j = march(t, .65, .085); return { j: holding(j), yaw: .3, beside: 1 }; }
    case "step_test": case "dual_task": return { j: march(t), yaw: .5 };
    case "tug": {
      const p = t % 11, far = 1.15, z = p < 1.2 ? 0 : p < 4.6 ? far * ease((p - 1.2) / 3.4) : p < 5.4 ? far : p < 8.8 ? far * (1 - ease((p - 5.4) / 3.4)) : 0;
      const walking = (p > 1.2 && p < 4.6) || (p > 5.4 && p < 8.8), about = p < 4.6 ? 0 : p < 5.4 ? ease((p - 4.6) / .8) : p < 8.8 ? 1 : 1 - ease((p - 8.8) / .6);
      let j = p < 1.2 ? sitStand(p / 1.2, "down") : p > 9.4 ? sitStand(1 - (p - 9.4) / 1.3, "down") : null;
      if (!j) {
        const f = i => { const c = Math.sin(t * 6 + i * Math.PI), s = i ? -1 : 1; return [s * .045, .04 + (walking ? Math.max(Math.cos(t * 6 + i * Math.PI), 0) * .04 : 0), walking ? c * .11 : 0]; };
        j = body({ feet: [f(0), f(1)], arms: "swing", reach: walking ? -.4 * Math.sin(t * 6) : 0, hip: [0, walking ? .512 : .525, 0] });
      }
      return { j: turned(j, about * Math.PI), yaw: 1.35, chair: 1, along: z, line: far, wide: 1 };
    }
    default: return { j: body(), yaw: .3 };
  }
}

// How far away the chair is when it's only there in case
const NEARBY = .52, HAS_IT_NEAR = ["heel_raise", "balance", "turn", "side_step", "step_test", "reach"];
function drawDemo(g, w, h, name, t, stage, dark, shade, { small, hold, near, still }) {
  const tones = WORKS[dark ? "dark" : "light"][BY_ARMS.includes(name) ? "arms" : "legs"];
  wear(tones);
  // Heels leave the floor by a few centimetres, which nobody can see from across a room. So the feet get a picture of their own
  if (name === "heel_raise" && !still) {
    if (small || w < 24 * rem()) return drawFeet(g, 0, 0, w, h, t, tones, shade);
    drawFeet(g, w * .42, h * .07, w * .54, h * .86, t, tones, shade);
    w *= .44; near = false;                               // the feet are next to them, so there's no room for the chair
  }
  const d = demo(name, t, stage, hold || near && name === "back_step"), pad = name === "arm_raise" || d.tall ? 1.27 : 1.1; near = near && HAS_IT_NEAR.includes(name);
  const u = Math.min(h * (small ? .88 : .8) / pad, d.wide ? w / 2.15 : w / (near ? 1.25 : name === "reach" || d.beside ? 1.05 : name === "side_step" ? 1 : .92));
  const floor = h * .93, cx = d.wide ? w / 2 - .5 * u : w / 2 + (d.chair ? .07 * u : near ? -.2 * u : name === "reach" ? -.12 * u : d.beside ? -.1 * u : 0);
  const tilt = name === "balance" ? .34 : .15;            // seen from slightly above
  const put = p => [cx + p[0] * u, floor - (p[1] - p[2] * tilt) * u];
  const s = Math.sin(d.yaw), c = Math.cos(d.yaw);
  g.fillStyle = shade;
  g.beginPath(); g.ellipse(cx + (d.along || 0) * u * s - (d.chair && !d.wide ? .1 * u : 0), floor, (d.circle ? .3 : d.chair && !d.wide ? .34 : .2) * u, .035 * u, 0, 0, 7); g.fill();
  if (d.line) { g.fillStyle = TOP_; g.fillRect(cx + d.line * s * u + .06 * u, floor - .11 * u, .03 * u, .15 * u); }
  if (d.chair) chair(g, put, u, d.yaw);
  // The chair's back is where the hand is, so it faces the same way as they do, a little behind
  if (d.beside) chair(g, p => put([p[0] + BESIDE * c, p[1], p[2] - BESIDE * s]), u, d.yaw);
  if (near) chair(g, p => put([p[0] + NEARBY, p[1], p[2] - .1]), u, -.4);
  const j = turned(d.j, d.yaw);
  j.yaw = d.yaw + (d.j.yaw || 0);
  const walk = p => put([p[0] + (d.along || 0) * s, p[1], p[2]]);
  paint(g, j, walk, u);
}
// Two feet from the side, up on the toes and down again, with the floor under them
function drawFeet(g, x, y, w, h, t, tones, shade) {
  const up = there(t, 3.2), u = h * 2.3, floor = y + h * .84, at = x + w * .46, r = v => v * u;
  g.save(); g.beginPath(); g.roundRect(x, y, w, h, Math.min(w, h) * .08); g.clip();
  g.fillStyle = shade; g.fillRect(x, floor, w, h);
  for (const [dx, leg, shoe] of [[.07, tones[4], tones[9]], [0, tones[3], tones[8]]]) {
    const toe = [at + r(.06 + dx), floor - r(.02)], ball = [at + r(.02 + dx), floor - r(.022)], a = .62 * up, heel = [ball[0] - r(.13) * Math.cos(a), ball[1] - r(.13) * Math.sin(a) - r(.004)];
    const ankle = [heel[0] + r(.035), heel[1] - r(.045)];
    limb(g, ankle, [ankle[0] + r(.012), y - r(.1)], r(.029), r(.052), leg);
    limb(g, heel, ball, r(.027), r(.022), shoe); limb(g, ball, toe, r(.022), r(.018), shoe);
  }
  g.restore();
}

// Who's here: you, or you with someone
function drawWho(g, w, h, two, t, shade) {
  const u = h * .86, floor = h * .95, breath = k => .006 * Math.sin(t * 1.5 + k);
  const at = x => p => [w / 2 + x * u + p[0] * u, floor - (p[1] - p[2] * .15) * u];
  const under = (x, r) => { g.fillStyle = shade; g.beginPath(); g.ellipse(w / 2 + x * u, floor, r * u, .032 * u, 0, 0, 7); g.fill(); };
  const stand = (x, yaw, k, arms) => { const j = turned(body({ side: breath(k), raise: arms }), yaw); paint(g, j, at(x), u); };
  under(0, two ? .44 : .24);
  if (two) { wear(FRIEND); stand(.2, -.35, 2, [8, 8]); }
  wear(WORKS.light.legs); stand(two ? -.2 : 0, two ? .35 : .3, 0, [8, 8]);
}

// How steady today: a hand on the chair, or both hands free and the chair a step away
function drawSupport(g, w, h, without, t, shade) {
  const u = h * .86, floor = h * .95, sway = .006 * Math.sin(t * 1.5 + (without ? 2 : 0)), yaw = without ? 0 : .3, c = Math.cos(yaw), s = Math.sin(yaw);
  const at = x => p => [w / 2 + x * u + p[0] * u, floor - (p[1] - p[2] * .15) * u], gap = without ? .56 : BESIDE, x = without ? -.27 : -.13;
  g.fillStyle = shade; g.beginPath(); g.ellipse(w / 2, floor, (without ? .5 : .44) * u, .032 * u, 0, 0, 7); g.fill();
  wear(WORKS.light.arms);
  chair(g, p => at(x)([p[0] + gap * c, p[1], p[2] - gap * s]), u, without ? -.4 : yaw);
  const j = body({ side: without ? sway : sway / 3, raise: without ? [26, 26] : [8, 8] });
  paint(g, turned(without ? j : holding(j), yaw), at(x), u);
}

// Is standing hard today? Staying in the chair, or getting up from it
function drawSeated(g, w, h, up, t, shade) {
  const u = h * .86, floor = h * .95, yaw = -.7, put = p => [w / 2 + p[0] * u, floor - (p[1] - p[2] * .15) * u], j = turned(sitStand(up ? .45 + .1 * Math.sin(t * 1.2) : 0, "down"), yaw);
  g.fillStyle = shade; g.beginPath(); g.ellipse(w / 2, floor, .3 * u, .032 * u, 0, 0, 7); g.fill();
  wear(up ? WORKS.light.legs : WORKS.light.arms); j.yaw = yaw;
  chair(g, put, u, yaw); paint(g, j, put, u);
}

// Where Renou goes: beside the TV at hip height, with the chair two big steps away
function drawPlace(g, w, h, shade, rem) {
  const u = Math.min(h * .72, w * .5), floor = h * .84, left = w * .04, at = x => p => [left + x * u + (p[2] || 0) * u * .98 + p[0] * u * .2, floor - p[1] * u];
  g.fillStyle = shade; g.fillRect(0, floor, w, rem * .16);
  g.fillStyle = "#998e87"; g.fillRect(left, floor - .44 * u, .30 * u, .44 * u);                                // the cabinet
  g.fillStyle = "#3f3734"; g.fillRect(left + .03 * u, floor - .92 * u, .035 * u, .42 * u); g.fillRect(left + .02 * u, floor - .46 * u, .1 * u, .02 * u); g.fillRect(left + .045 * u, floor - .5 * u, .012 * u, .06 * u);
  // Renou: the same white slab with a dark ring and an orange button as everywhere else, turned a little so it can be recognised
  g.fillStyle = "#ffffff"; g.strokeStyle = "#564c47"; g.lineWidth = rem * .14; g.beginPath(); g.roundRect(left + .12 * u, floor - .535 * u, .175 * u, .09 * u, .018 * u); g.fill(); g.stroke();
  for (const [colour, r] of [["#3f3734", .035], ["#b05215", .022]]) { g.fillStyle = colour; g.beginPath(); g.arc(left + .2075 * u, floor - .49 * u, r * u, 0, 7); g.fill(); }
  wear(WORKS.light.legs);
  const yaw = -1.3, x = left + 1.42 * u, put = p => [x + p[0] * u, floor - (p[1] - p[2] * .1) * u];
  chair(g, put, u, yaw); const j = turned(sitStand(0, "down"), yaw); j.yaw = yaw; paint(g, j, put, u);
  g.strokeStyle = g.fillStyle = "#564c47"; g.lineWidth = rem * .16;
  const y = floor + rem * 1.7, a = left + .27 * u, b = x - .12 * u;
  g.beginPath(); g.moveTo(a, y); g.lineTo(b, y); for (const e of [a, b]) { g.moveTo(e, y - rem * .5); g.lineTo(e, y + rem * .5); } g.stroke();
  g.font = `600 ${1.7 * rem}px ${getComputedStyle(document.body).fontFamily}`; g.textAlign = "center"; g.fillText("Two big steps", (a + b) / 2, y + rem * 2.5);
}

// ---- tracked joints -> the same body. MediaPipe numbering.
const IDS = { S: [11, 12], E: [13, 14], W: [15, 16], H: [23, 24], K: [25, 26], A: [27, 28], T: [31, 32] };
const seen = p => p && p[2] >= .5;

function fromJoints(kp, mirror) {
  const j = {}, mid = (a, b) => seen(a) && seen(b) ? [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0] : null;
  for (const k in IDS) j[k] = IDS[k].map(i => seen(kp[i]) ? [kp[i][0], kp[i][1], 0] : null);
  j.chest = mid(kp[11], kp[12]); j.hip = mid(kp[23], kp[24]);
  if (!j.chest || !j.hip) return null;
  const torso = Math.hypot(j.chest[0] - j.hip[0], j.chest[1] - j.hip[1]);
  const width = (mirror ? -1 : 1) * (kp[11][0] - kp[12][0]) / torso, nose = (kp[0][0] - j.chest[0]) / torso;
  j.yaw = Math.abs(width) < .3 ? (nose < 0 ? -1 : 1) * Math.PI / 2 : width < 0 ? Math.PI : 0;
  j.head = [j.chest[0] + (kp[0][0] - j.chest[0]) * .6, j.chest[1] - torso * .45, 0];
  j.torso = torso;
  return j;
}
