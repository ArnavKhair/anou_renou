// The coach who shows each movement, and the same body drawn from tracked joints.
// Joints are [x, y, z]: x across, y up, z towards the viewer. A standing person is 1 tall.
"use strict";

const SKIN = "#c68a63", SKIN_FAR = "#aa7350";
let SHIRT, SHIRT_FAR, PANTS, PANTS_FAR;
const HAIR = "#c9c4c0", SHOE = "#ffffff", SHOE_FAR = "#cfd3d8",
      WOOD = "#b0a59e", WOOD_DARK = "#837871";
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

// Shirt and trousers, near and far side, in the team's colours. The coach is orange, the person blue
const wear = (a, b, c, d) => { SHIRT = a; SHIRT_FAR = b; PANTS = c; PANTS_FAR = d; };
const COACH = ["#f4863f", "#b05215", "#564c47", "#3f3734"], YOU = ["#70d3e4", "#4ba2b1", "#998e87", "#837871"];

// `put` turns a joint into canvas pixels, `u` is pixels per body height
function paint(g, j, put, u) {
  const P = {}, z = {};
  for (const k of "SEWHKAT") { P[k] = j[k].map(p => p && put(p)); z[k] = j[k].map(p => p ? p[2] : 0); }
  const nearer = z.S[0] + z.H[0] >= z.S[1] + z.H[1] ? 0 : 1, order = [1 - nearer, nearer];
  const apart = Math.abs(z.S[0] - z.S[1]) > .05;
  const leg = (i, far) => {
    limb(g, P.A[i] && [P.A[i][0], P.A[i][1] + .01 * u], P.T[i], .026 * u, .02 * u, far ? SHOE_FAR : SHOE);
    limb(g, P.K[i], P.A[i], .038 * u, .025 * u, far ? PANTS_FAR : PANTS);
    limb(g, P.H[i], P.K[i], .054 * u, .04 * u, far ? PANTS_FAR : PANTS);
  };
  const arm = (i, far) => {
    limb(g, P.E[i], P.W[i], .024 * u, .019 * u, far ? SKIN_FAR : SKIN);
    if (P.W[i]) limb(g, P.W[i], P.W[i], .025 * u, .025 * u, far ? SKIN_FAR : SKIN);
    limb(g, P.S[i], P.E[i], .037 * u, .031 * u, far ? SHIRT_FAR : SHIRT);
  };
  const inFront = i => z.W[i] >= z.S[i] - .02;
  if (apart || !inFront(order[0])) arm(order[0], true);
  if (!apart && !inFront(order[1])) arm(order[1], true);
  const facingAway = Math.cos(j.yaw) < -.2;
  const legOrder = z.K[0] > z.K[1] ? [1, 0] : [0, 1];
  (apart ? order : legOrder).forEach((i, n) => leg(i, n === 0 && (apart || Math.abs(z.K[0] - z.K[1]) > .05)));
  // trunk
  const hem = put(j.hip), chest = put(j.chest);
  const [a, b] = P.S, [c, d] = P.H;
  if (a && b && c && d) {
    g.fillStyle = g.strokeStyle = SHIRT; g.lineJoin = "round"; g.lineWidth = .088 * u;
    const low = p => [p[0] + (chest[0] - hem[0]) * .1, p[1] + (chest[1] - hem[1]) * .1];
    const [e, f] = [low(d), low(c)];
    g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.lineTo(...e); g.lineTo(...f); g.closePath(); g.fill(); g.stroke();
  }
  // head and neck
  const h = put(j.head), r = .064 * u, s = Math.sin(j.yaw), k = Math.cos(j.yaw);
  const nape = [chest[0], chest[1] - .02 * u];
  limb(g, nape, h, .03 * u, .03 * u, SKIN_FAR);
  g.fillStyle = HAIR; g.beginPath(); g.ellipse(h[0] - s * .1 * r, h[1] - .06 * r, r * 1.08, r * 1.12, 0, 0, 7); g.fill();
  if (!facingAway) {
    g.save(); g.beginPath(); g.ellipse(h[0], h[1], r * 1.04, r * 1.1, 0, 0, 7); g.clip();
    g.fillStyle = SKIN; g.beginPath(); g.ellipse(h[0] + s * .5 * r, h[1] + .3 * r, r * (.55 + .32 * Math.abs(k)), r * .98, 0, 0, 7); g.fill();
    g.restore();
    if (Math.abs(s) > .5) { g.fillStyle = SKIN; g.beginPath(); g.arc(h[0] + Math.sign(s) * r * 1.02, h[1] + .22 * r, r * .16, 0, 7); g.fill(); }
  }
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
const STANCE = [
  [[.03, .04, 0], [-.03, .04, 0]], [[.03, .04, .045], [-.03, .04, -.045]],
  [[.004, .04, .07], [-.004, .04, -.07]], [[.012, .04, 0], [-.05, .13, -.05]]];

function demo(name, t, stage = 0) {
  const hold = (t % 6), up = ease(hold / 1.6) * ease((5.4 - hold) / 1.6);
  switch (name) {
    case "sit": return { j: sitStand(1 - ease((t % 5 - .6) / 1.7), "down"), yaw: .85, chair: 1 };
    case "stand": return { j: sitStand(ease((t % 5 - .6) / 1.7), "down"), yaw: .85, chair: 1 };
    case "chair_stand": return { j: sitStand(upDown(t, 3.2)), yaw: .95, chair: 1 };
    case "five_stand": return { j: sitStand(upDown(t, 2.3)), yaw: .95, chair: 1 };
    case "arm_raise": return { j: body({ raise: [8 + 152 * up, 8 + 152 * up] }), yaw: 0 };
    case "balance": {
      const feet = STANCE[stage].map(f => [...f]);
      const w = Math.sin(t * 1.7) * .012 + Math.sin(t * 2.9) * .006;
      return { j: body({ feet, side: w, raise: stage === 3 ? [48 + w * 500, 48 - w * 500] : [22, 22] }), yaw: .45 };
    }
    case "turn": {
      const p = t % 12, a = p < 5 ? -ease((p - .5) / 4) : p < 6.5 ? -1 : ease((p - 7) / 4) - 1;
      const w = (p > .5 && p < 4.5) || (p > 7 && p < 11);
      const s = Math.sin(t * 7) * (w ? .035 : 0);
      return { j: body({ feet: [[.055, .04 + Math.max(s, 0), 0], [-.055, .04 + Math.max(-s, 0), 0]], raise: [14, 14] }), yaw: a * 2 * Math.PI, circle: 1 };
    }
    case "reach": return { j: body({ hip: [0, .52, -.05 * up], lean: .62 * up, arms: "reach", feet: [[.05, .04, 0], [-.05, .04, 0]] }), yaw: 1.35, reach: up };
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

function drawDemo(g, w, h, name, t, stage) {
  wear(...COACH);
  const d = demo(name, t, stage), pad = name === "arm_raise" ? 1.27 : 1.1;
  const u = Math.min(h * .88 / pad, d.wide ? w / 2.15 : w / (name === "reach" ? 1.05 : .92));
  const floor = h * .93, cx = d.wide ? w / 2 - .5 * u : w / 2 + (d.chair ? .07 * u : name === "reach" ? -.12 * u : 0);
  const tilt = name === "balance" ? .34 : .15;            // seen from slightly above
  const put = p => [cx + p[0] * u, floor - (p[1] - p[2] * tilt) * u];
  const s = Math.sin(d.yaw), c = Math.cos(d.yaw);
  g.fillStyle = "rgba(20,30,40,.13)";
  g.beginPath(); g.ellipse(cx + (d.along || 0) * u * s - (d.chair && !d.wide ? .1 * u : 0), floor, (d.circle ? .3 : d.chair && !d.wide ? .34 : .2) * u, .035 * u, 0, 0, 7); g.fill();
  if (d.line) { g.fillStyle = "#b05215"; g.fillRect(cx + d.line * s * u + .06 * u, floor - .012 * u, .035 * u, .026 * u); }
  if (d.chair) chair(g, put, u, d.yaw);
  const j = turned(d.j, d.yaw);
  j.yaw = d.yaw + (d.j.yaw || 0);
  const walk = p => put([p[0] + (d.along || 0) * s, p[1], p[2]]);
  paint(g, j, walk, u);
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
