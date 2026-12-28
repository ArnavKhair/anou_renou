"""Keeps Renou on the right person when a helper is in the picture too.

The pose model hands over everyone it sees, in no particular order. At the start of a session the person lifts a hand
(`Meet` in app.py) and that's who is followed from then on. In every picture this decides which body is theirs from
two things: where they just were, and the colour of what they're wearing. The helper is followed the same way, so that
Renou knows when the helper is in front of them, or gives them a hand.

When it can't tell, it says so (`frame.trouble`) and hands over nobody. A gap can be done again; the wrong person's
movements can't be spotted afterwards.

Colour is six numbers per body, from the chest and the belly. Distances are in torso-lengths."""
import math
from dataclasses import dataclass

import numpy as np

import config as C
import pose as P
from steady import Steady

TRUNK = [P.L_SHOULDER, P.R_SHOULDER, P.L_HIP, P.R_HIP]
ARMS = ((P.L_SHOULDER, P.L_ELBOW, P.L_WRIST), (P.R_SHOULDER, P.R_ELBOW, P.R_WRIST))


def middle(kp):
    return kp[TRUNK, :2].mean(axis=0)


def size(kp):
    return max(P.dist(kp[TRUNK[:2], :2].mean(axis=0), kp[TRUNK[2:], :2].mean(axis=0)), 1e-3)


def clothes(image, kp):
    """Average colour of the chest and of the belly, as [lightness, a, b] each. None if they're out of the picture.
    Lightness counts for less, since it changes with the light."""
    import cv2
    h, w = image.shape[:2]
    top, low = kp[TRUNK[:2], :2].mean(axis=0) * h, kp[TRUNK[2:], :2].mean(axis=0) * h
    tall = size(kp) * h
    half = max(0.3 * abs(kp[P.L_SHOULDER, 0] - kp[P.R_SHOULDER, 0]) * h, 0.1 * tall)     # side on it's narrow
    out = []
    for at in (0.3, 0.7):
        x, y = top + (low - top) * at
        box = [int(max(v, 0)) for v in (y - 0.15 * tall, y + 0.15 * tall, x - half, x + half)]
        patch = image[box[0]:box[1], box[2]:min(box[3], w)]
        if patch.size == 0:
            return None
        patch = cv2.resize(patch, (8, 8), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        lab = np.median(cv2.cvtColor(patch, cv2.COLOR_BGR2LAB).reshape(-1, 3), axis=0)
        out += [round(float(v), 1) for v in lab * (0.5, 1, 1)]
    return out


def unlike(a, b):
    """How different two sets of clothes look. 0 = the same; None = can't say."""
    if a is None or b is None:
        return None
    a, b = np.reshape(a, (2, 3)), np.reshape(b, (2, 3))
    return float(np.linalg.norm(a - b, axis=1).mean())


@dataclass
class Track:
    """One of the two people: where they were last, how big they looked and what they wear."""
    t: float
    at: np.ndarray
    size: float
    look: list | None = None           # now, following changes in the light
    first: list | None = None          # as it was when Renou met them

    def far(self, kp):
        """Torso-lengths away, plus a penalty for being bigger or smaller (nearer or further from the camera)."""
        return P.dist(middle(kp), self.at) / self.size + abs(math.log(size(kp) / self.size))

    def near(self, kp, t):
        """1 = right where they were, 0 = too far. The longer they've been out of sight, the less this says."""
        gone = t - self.t
        return math.exp(-self.far(kp) / (0.5 + 2 * gone)) * math.exp(-gone / 2)

    def unlike(self, look):
        found = [d for d in (unlike(look, self.look), unlike(look, self.first)) if d is not None]
        return min(found) if found else None

    def move(self, t, kp, look, learn):
        dt = t - self.t
        self.t, self.at = t, middle(kp)
        self.size += (size(kp) - self.size) * min(dt * 3, 1)
        if learn and look is not None:
            self.look = look if self.look is None else [a + (b - a) * min(dt * 0.3, 1) for a, b in zip(self.look, look)]


class Follow:
    def __init__(self):
        self.reset()

    def reset(self):
        self.me = self.other = None
        self.people = 0                            # how many there were at most, once locked
        self.steady, self.steady_other = Steady(), Steady()
        self.trouble_since = None

    @property
    def locked(self):
        return self.me is not None

    def lock(self, frame, index):
        """This body is the person. If there's one more, that's the helper."""
        tracks = [Track(frame.t, middle(kp), size(kp), look, look) for kp, look in self._seen(frame)]
        self.me = tracks.pop(index)
        self.other = tracks[0] if tracks else None
        self.people = max(self.people, len(tracks) + 1)
        self.trouble_since = None

    @staticmethod
    def _seen(frame):
        looks = frame.looks or [None] * len(frame.bodies)
        return list(zip(frame.bodies, looks))

    def __call__(self, frame):
        """Fills in frame.kp (the person), frame.other (the helper) and frame.trouble."""
        if frame.bodies is None:                   # a source that only ever sees one person
            return
        seen = self._seen(frame)
        if not self.locked:                        # on their own, or not met yet
            mine = 0 if len(seen) == 1 else None
        else:
            mine = self._choose(frame, seen)
        if frame.other is not None:
            frame.other = self.steady_other(frame.t, frame.other).round(5)
        if mine is not None:
            frame.kp = self.steady(frame.t, seen[mine][0]).round(5)
            if frame.masks:
                frame.mask = frame.masks[mine]

    def _is_mine(self, t, kp, look):
        """From -1 (the helper) to 1 (the person)."""
        me, other = self.me.near(kp, t), self.other.near(kp, t) if self.other else 0.0
        place = (me - other) / (me + other + 0.05)
        mine = self.me.unlike(look)
        if mine is None:
            return place
        if self.other is None:                     # nobody to compare with: does it look like them at all?
            return place + (0.25 if mine < C.FOLLOW_SAME_LOOK else -0.6)
        theirs = self.other.unlike(look)
        apart = unlike(self.me.look, self.other.look)
        if theirs is None or apart is None or apart < C.FOLLOW_LOOKS_APART:
            return place                           # dressed too much alike for colour to help
        return place + 1.5 * (theirs - mine) / (theirs + mine + 1e-6)

    def _choose(self, frame, seen):
        """Which body is the person's, or None."""
        t = frame.t
        scores = [self._is_mine(t, *s) for s in seen]
        mine = other = None
        if len(seen) >= 2:
            a, b = (int(i) for i in np.argsort(scores)[::-1][:2])
            if scores[a] - scores[b] > 0.3 and scores[a] > -0.35:
                mine, other = a, b
        elif seen:
            if scores[0] > 0.35:
                mine = 0
            elif scores[0] < -0.35:
                other = 0
        helper = frame.other = seen[other][0] if other is not None else None
        if helper is not None:
            close = abs(middle(helper)[0] - self.me.at[0]) < C.FOLLOW_CLOSE * self.me.size
        elif len(seen) >= 2:
            close = mine is None and abs(middle(seen[0][0])[0] - middle(seen[1][0])[0]) < C.FOLLOW_CLOSE * self.me.size
        else:                                      # someone's there, but who?
            close = mine is None and bool(seen) and self.other is not None \
                and min(self.me.far(kp) for kp, _ in seen) < C.FOLLOW_CLOSE
        # The model sometimes "sees" a hidden person through the one in front. Their clothes give it away
        if mine is not None and close and scores[mine] < 0:
            mine = None
        clear = not close
        if mine is not None:
            self.me.move(t, *seen[mine], learn=clear)
        if other is not None:
            if self.other is None:
                self.other = Track(t, middle(helper), size(helper), seen[other][1], seen[other][1])
                self.people = 2
            self.other.move(t, *seen[other], learn=clear and mine is not None)
        self._judge(frame, mine, close, bool(seen))
        return mine

    def _judge(self, frame, mine, close, anyone):
        """"blocked" = the helper is in front of them. "unsure" = someone's there, but it may not be them."""
        if mine is not None or not anyone:
            self.trouble_since = None
            return
        if close:
            frame.trouble = "blocked"
        self.trouble_since = frame.t if self.trouble_since is None else self.trouble_since
        if not close and frame.t - self.trouble_since >= C.FOLLOW_UNSURE_S:
            frame.trouble = "unsure"


class HandUp:
    """Notices when exactly one person has held a hand up high for a moment."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.since = self.at = None
        self.both = False
        self.share = 0.0

    @staticmethod
    def up(kp):
        return any(kp[w, 2] >= C.MIN_VISIBILITY and kp[s, 1] - kp[w, 1] > C.HAND_UP * size(kp) for s, _, w in ARMS)

    def update(self, t, bodies):
        """The body's number once it has been held long enough, else None."""
        up = [i for i, kp in enumerate(bodies) if self.up(kp)]
        self.both = len(up) > 1
        if len(up) != 1:
            if self.both or self.since is None or t - self.last > 0.3:         # a flicker doesn't start it again
                self.reset_hold()
            return None
        at = middle(bodies[up[0]])
        if self.since is None or P.dist(at, self.at) > 0.6 * size(bodies[up[0]]):
            self.since = t
        self.at, self.last = at, t
        self.share = min((t - self.since) / C.HAND_UP_S, 1.0)
        return up[0] if self.share >= 1 else None

    def reset_hold(self):
        self.since, self.share = None, 0.0


# ---- is the helper giving them a hand? --------------------------------------
def _to_line(p, a, b):
    ab = b - a
    u = np.clip(np.dot(p - a, ab) / (np.dot(ab, ab) + 1e-9), 0, 1)
    return float(np.linalg.norm(p - a - u * ab))


def _to_trunk(p, kp):
    """0 inside the shoulders and hips, else the distance to their edge."""
    corners = kp[[P.L_SHOULDER, P.R_SHOULDER, P.R_HIP, P.L_HIP], :2]
    edges = list(zip(corners, np.roll(corners, -1, axis=0)))
    side = [np.cross(np.append(b - a, 0), np.append(p - a, 0))[2] for a, b in edges]
    return 0.0 if min(side) >= 0 or max(side) <= 0 else min(_to_line(p, a, b) for a, b in edges)


def _hands(kp):
    """Each hand as (where, seen, hanging). A hidden one is the model's guess, which is good enough to say whether it's
    behind someone. Halfway from the wrist to the knuckles, because that's where a hand holds on."""
    down = kp[TRUNK[2:], :2].mean(axis=0) - kp[TRUNK[:2], :2].mean(axis=0)
    for (s, _, w), knuckle in zip(ARMS, (P.L_INDEX, P.R_INDEX)):
        if not P.seen(kp, s):
            continue
        arm = kp[w, :2] - kp[s, :2]
        cos = np.dot(arm, down) / (np.linalg.norm(arm) * np.linalg.norm(down) + 1e-9)
        hanging = math.degrees(math.acos(np.clip(cos, -1, 1))) < C.TOUCH_ARM_OUT
        hand = kp[[w, knuckle], :2].mean(axis=0) if kp[knuckle, 2] > 0 else kp[w, :2]
        yield hand, P.seen(kp, w), hanging


def _arms(kp, lower_only=False):
    """The arms as lines, as far as they can be seen."""
    return [(kp[a, :2], kp[b, :2]) for s, e, w in ARMS for a, b in ([(e, w)] if lower_only else [(s, e), (e, w)])
            if P.seen(kp, a, b)]


def touching(kp, helper, own_hands=True):
    """(where, whether that's plain to see) if one of them has a hand on the other, else None. Seen from the front only: a hand held just in front of
    someone looks the same as one that touches them.
    `own_hands` off: the exercise itself puts the person's arms out, so theirs say nothing."""
    if P.shoulder(kp) is None or P.shoulder(helper) is None:
        return None
    mine = size(kp)
    if abs(math.log(size(helper) / mine)) > C.TOUCH_DEPTH:         # nearer or further from the camera
        return None

    def on(hand, seen, hanging, other):
        """Is this hand on the other one?"""
        if not seen:                               # out of sight behind them: holding their back or their waist
            return _to_trunk(hand, other) < 0.5 * C.TOUCH * mine
        if hanging:                                # next to each other, or hand in hand? Only if they really meet
            return any(_to_line(hand, *arm) < 0.5 * C.TOUCH * mine for arm in _arms(other, lower_only=True))
        return _to_trunk(hand, other) < C.TOUCH * mine or any(_to_line(hand, *arm) < C.TOUCH * mine for arm in _arms(other))

    for hand, seen, hanging in _hands(helper):
        if on(hand, seen, hanging, kp):
            return hand, seen
        # A hand that's held can't be seen: the helper's covers it. So: their raised hand, right where the person's went
        # out of sight. One hidden by the person's own body doesn't count, as that happens in every turn
        if seen and not hanging and any(not s and P.dist(hand, held) < C.TOUCH_HELD * mine
                                        and _to_trunk(held, kp) > C.TOUCH * mine for held, s, _ in _hands(kp)):
            return hand, False
    if own_hands:
        for hand, seen, hanging in _hands(kp):
            if seen and on(hand, seen, hanging, helper):
                return hand, True
    return None
