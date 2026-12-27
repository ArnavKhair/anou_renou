"""Keeps the tracked body from jumping about.

The pose model looks at each picture almost afresh, so now and then a hand lands on a chair leg, the knees swap
sides, or an ankle vanishes for a moment. Each of those is over within a few pictures. This sits between the
model and everything else, and for every joint it:

1. swaps left and right back if an arm or a leg has suddenly changed sides
2. ignores a jump no body could make, unless the next few pictures agree that the joint really is there
3. never lets a limb stretch longer than it has been measured to be
4. leans on the joint's recent movement when the model is unsure, and smooths: a lot when still, little when moving
5. keeps showing a joint through a short gap, and brings it in or drops it only once that's settled

Distances are in torso-lengths, so it works the same near or far."""
import numpy as np

import config as C
import pose as P

LIMBS = [((P.L_ELBOW, P.L_WRIST), (P.R_ELBOW, P.R_WRIST)),
         ((P.L_KNEE, P.L_ANKLE, P.L_HEEL, P.L_TOE), (P.R_KNEE, P.R_ANKLE, P.R_HEEL, P.R_TOE))]
# (from, to), from the body outwards
BONES = [(P.L_SHOULDER, P.L_ELBOW), (P.R_SHOULDER, P.R_ELBOW), (P.L_ELBOW, P.L_WRIST), (P.R_ELBOW, P.R_WRIST),
         (P.L_HIP, P.L_KNEE), (P.R_HIP, P.R_KNEE), (P.L_KNEE, P.L_ANKLE), (P.R_KNEE, P.R_ANKLE)]
TRUNK = [P.L_SHOULDER, P.R_SHOULDER, P.L_HIP, P.R_HIP]


class Steady:
    def __init__(self):
        self.min_cutoff = np.full(33, C.STEADY_CUTOFF_LIMBS)
        self.min_cutoff[TRUNK] = C.STEADY_CUTOFF_TRUNK
        self.reset()

    def reset(self):
        self.t = self.x = None

    def _begin(self, t, x, sure):
        self.t, self.x, self.v = t, x.copy(), np.zeros((33, 2))
        self.sure = sure.copy()                    # smoothed confidence
        self.shown = sure >= C.MIN_VISIBILITY
        self.odd = np.zeros(33, int)               # pictures in a row that didn't fit
        self.odd_at = x.copy()
        self.gap = np.zeros(33)                    # seconds since the joint was last seen properly
        self.swapped = [0, 0]
        self.size = self._torso(x) or 0.2
        self.length = {b: [] for b in BONES}

    @staticmethod
    def _torso(x):
        return float(np.linalg.norm(x[TRUNK[:2]].mean(0) - x[TRUNK[2:]].mean(0)))

    def __call__(self, t, kp):
        """33 x 3 in, 33 x 3 out: x, y, visibility."""
        new, sure = kp[:, :2].copy(), kp[:, 2].copy()
        if self.t is None or t - self.t > 0.5:     # first sight, or back after a gap
            self._begin(t, new, sure)
            return self._out()
        dt = max(t - self.t, 1e-3)
        self.t = t
        # Where each joint should be by now, if it goes on as it was
        expected = self.x + self.v * dt
        # Once shown, a joint stays unless the model is clearly losing it, or it leaves the picture
        good = sure >= np.where(self.shown, C.MIN_VISIBILITY - 0.2, C.MIN_VISIBILITY)
        body = np.median((new - expected)[TRUNK], axis=0) if good[TRUNK].all() else np.zeros(2)
        self.size += (np.clip(self._torso(new), 0.5 * self.size, 2 * self.size) - self.size) * min(dt * 2, 1)

        self._unswap(new, sure, expected + body)
        self._ignore_jumps(new, sure, expected, body, dt)
        self._limit_lengths(new, sure)

        # One Euro filter, slower for joints the model isn't sure of
        self.sure += (sure - self.sure) * min(dt * 8, 1)
        trust = np.clip((np.minimum(sure, self.sure) - 0.2) / 0.5, 0.15, 1.0)
        a_v = _alpha(C.STEADY_SPEED_CUTOFF, dt)
        self.v += a_v * ((new - self.x) / dt - self.v)
        speed = np.linalg.norm(self.v, axis=1) / self.size
        a = _alpha((self.min_cutoff + C.STEADY_BETA * speed) * trust, dt)[:, None]
        self.x = a * new + (1 - a) * self.x

        # Seen or not, without blinking
        self.gap = np.where(good, 0.0, self.gap + dt)
        self.shown = np.where(self.shown, self.gap < C.STEADY_GAP_S, self.sure >= C.MIN_VISIBILITY + 0.1)
        return self._out()

    def _unswap(self, new, sure, expected):
        for k, (left, right) in enumerate(LIMBS):
            l, r = list(left), list(right)
            if min(sure[l[0]], sure[r[0]]) < 0.3:
                continue
            as_is = np.linalg.norm(new[l + r] - expected[l + r], axis=1).mean()
            other = np.linalg.norm(new[r + l] - expected[l + r], axis=1).mean()
            if as_is > 0.25 * self.size and other < 0.5 * as_is and self.swapped[k] < C.STEADY_DOUBT_FRAMES * 3:
                new[l + r], sure[l + r] = new[r + l], sure[r + l]
                self.swapped[k] += 1
            else:
                self.swapped[k] = 0

    def _ignore_jumps(self, new, sure, expected, body, dt):
        off = np.linalg.norm(new - expected - body, axis=1) / self.size
        limit = C.STEADY_JUMP * np.clip(sure, 0.4, 1.0) * max(dt * 30, 1) + 0.5 * np.linalg.norm(self.v, axis=1) * dt / self.size
        jump = off > limit
        same_place = np.linalg.norm(new - self.odd_at, axis=1) < 2 * C.STEADY_JUMP * self.size
        self.odd = np.where(jump, np.where((self.odd == 0) | same_place, self.odd + 1, 1), 0)
        self.odd_at = np.where(jump[:, None], new, self.odd_at)
        doubt = jump & (self.odd < C.STEADY_DOUBT_FRAMES)
        # Meanwhile it carries on with the body, slowing down
        new[doubt] = (self.x + 0.6 * self.v * dt + body)[doubt]

    def _limit_lengths(self, new, sure):
        for bone in BONES:
            a, b = bone
            reach = np.linalg.norm(new[b] - new[a]) / self.size
            seen = self.length[bone]
            if len(seen) >= 30:
                longest = np.percentile(seen, 95) * 1.15
                if reach > longest:
                    new[b] = new[a] + (new[b] - new[a]) * longest / reach
                    reach = longest
            if min(sure[a], sure[b]) > 0.7:
                seen.append(reach)
                del seen[:-300]

    def _out(self):
        seen = np.where(self.shown, np.maximum(self.sure, C.MIN_VISIBILITY), 0.0)
        return np.column_stack([self.x, seen])


def _alpha(cutoff, dt):
    r = 2 * np.pi * cutoff * dt
    return r / (r + 1)
