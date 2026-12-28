"""Keypoints and the helpers built on them.

Coordinates are in picture heights: x runs 0..aspect, y runs 0..1 downwards, so
distances are the same in both directions. Only ratios (to torso length or to the
sit/stand heights) are used for decisions, never raw values.

Shoulders and hips are all any test needs. Knees and ankles are extra.
"""
from collections import deque
from dataclasses import dataclass

import numpy as np

import config as C

NOSE = 0
L_SHOULDER, R_SHOULDER = 11, 12
L_ELBOW, R_ELBOW = 13, 14
L_WRIST, R_WRIST = 15, 16
L_INDEX, R_INDEX = 19, 20
L_HIP, R_HIP = 23, 24
L_KNEE, R_KNEE = 25, 26
L_ANKLE, R_ANKLE = 27, 28
L_HEEL, R_HEEL = 29, 30
L_TOE, R_TOE = 31, 32

BONES = [
    (L_SHOULDER, R_SHOULDER), (L_HIP, R_HIP),
    (L_SHOULDER, L_ELBOW), (L_ELBOW, L_WRIST), (R_SHOULDER, R_ELBOW), (R_ELBOW, R_WRIST),
    (L_SHOULDER, L_HIP), (R_SHOULDER, R_HIP),
    (L_HIP, L_KNEE), (L_KNEE, L_ANKLE), (R_HIP, R_KNEE), (R_KNEE, R_ANKLE),
    (L_ANKLE, L_HEEL), (L_HEEL, L_TOE), (R_ANKLE, R_HEEL), (R_HEEL, R_TOE),
]


@dataclass
class Frame:
    """What every pose source hands over, whichever camera is behind it."""
    t: float                          # seconds, only ever increasing
    kp: np.ndarray | None = None      # 33 x 3: x, y, visibility. None = the person isn't seen
    brightness: float = 120.0
    contrast: float = 50.0
    image: np.ndarray | None = None   # BGR, for display only, never saved
    mask: np.ndarray | None = None    # person mask, only in silhouette mode
    # Everyone in the picture, straight from the pose model. None = this source only ever sees the person.
    # follow.py works out who is who, and fills in kp, other and trouble
    bodies: list | None = None
    looks: list | None = None         # the colour of each one's clothes
    masks: list | None = None
    other: np.ndarray | None = None   # the helper
    touch: tuple | None = None        # where one of them has held on to the other for long enough to count as help
    trouble: str = ""                 # "blocked": the helper is in front of the person. "unsure": can't tell who's who
    aspect: float = 16 / 9
    depth: np.ndarray | None = None   # metres per keypoint; filled in from Level 2 on

    @property
    def covered(self):
        return self.brightness < C.COVER_BRIGHTNESS or self.contrast < C.COVER_CONTRAST


def seen(kp, *ids):
    return kp is not None and all(kp[i, 2] >= C.MIN_VISIBILITY for i in ids)


def joint(kp, left, right):
    """Middle of a left/right pair. Side-on the far one is often hidden, so one is enough."""
    if kp is None:
        return None
    ok = [i for i in (left, right) if kp[i, 2] >= C.MIN_VISIBILITY]
    return kp[ok, :2].mean(axis=0) if ok else None


def hip(kp):
    return joint(kp, L_HIP, R_HIP)


def knee(kp):
    return joint(kp, L_KNEE, R_KNEE)


def ankle(kp):
    return joint(kp, L_ANKLE, R_ANKLE)


def shoulder(kp):
    return joint(kp, L_SHOULDER, R_SHOULDER)


def dist(a, b):
    return float(np.linalg.norm(np.asarray(a) - np.asarray(b)))


def near_side(kp):
    """(hip, knee, ankle) ids of whichever leg is seen better."""
    left, right = (L_HIP, L_KNEE, L_ANKLE), (R_HIP, R_KNEE, R_ANKLE)
    return left if kp[list(left), 2].min() >= kp[list(right), 2].min() else right


def knee_angle(kp):
    """Knee angle of the better-seen leg in degrees. 180 = straight. None if not seen."""
    if kp is None:
        return None
    ids = near_side(kp)
    if not seen(kp, *ids):
        return None
    h, k, a = (kp[i, :2] for i in ids)
    u, v = h - k, a - k
    cos = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def leg_length(kp):
    """Hip to ankle. Only meaningful while standing."""
    h, a = hip(kp), ankle(kp)
    return None if h is None or a is None else dist(h, a)


def torso_length(kp):
    """Middle of the shoulders to middle of the hips: the ruler for everything."""
    s, h = shoulder(kp), hip(kp)
    return None if s is None or h is None else dist(s, h)


def upper_seen(kp):
    return kp is not None and shoulder(kp) is not None and hip(kp) is not None


def knees_seen(kp):
    return seen(kp, L_KNEE, R_KNEE)


def feet_seen(kp):
    return seen(kp, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE)


def facing(kp):
    """Signed shoulder width: positive facing the camera, near 0 side on, negative facing away.
    The camera picture isn't mirrored, so someone facing it has their left shoulder at the larger x."""
    if not seen(kp, L_SHOULDER, R_SHOULDER):
        return None
    return float(kp[L_SHOULDER, 0] - kp[R_SHOULDER, 0])


def arm_angle(kp, left):
    """Upper arm against the trunk in degrees: 0 hanging down, 90 level, 180 straight up."""
    s, e = (L_SHOULDER, L_ELBOW) if left else (R_SHOULDER, R_ELBOW)
    if not upper_seen(kp) or not seen(kp, s, e):
        return None
    trunk, arm = hip(kp) - shoulder(kp), kp[e, :2] - kp[s, :2]
    cos = np.dot(trunk, arm) / (np.linalg.norm(trunk) * np.linalg.norm(arm) + 1e-9)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


class HeldPeak:
    """The highest value kept up for `seconds`, so one jumpy frame can't set a record."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.buf = deque()
        self.best = None

    def update(self, t, value):
        self.buf.append((t, value))
        while len(self.buf) > 2 and t - self.buf[1][0] >= self.seconds:
            self.buf.popleft()
        if t - self.buf[0][0] >= self.seconds:
            low = min(v for _, v in self.buf)
            self.best = low if self.best is None else max(self.best, low)


class Still:
    """True once a set of numbers has stayed within `tol` for `seconds`."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.buf = deque()

    def reset(self):
        self.buf.clear()

    def update(self, t, values, tol):
        self.buf.append((t, np.asarray(values, float).ravel()))
        # keep one sample older than the window so the span really covers it
        while len(self.buf) > 2 and t - self.buf[1][0] >= self.seconds:
            self.buf.popleft()
        if t - self.buf[0][0] < self.seconds:
            return False
        arr = np.array([v for _, v in self.buf])
        # Ignore the most extreme tenth each way: a jittery camera isn't a moving person
        return bool(np.ptp(np.percentile(arr, (10, 90), axis=0), axis=0).max() <= tol)

    @property
    def share(self):
        """0..1: how much of the still period has been collected."""
        return min((self.buf[-1][0] - self.buf[0][0]) / self.seconds, 1.0) if self.buf else 0.0

    def median(self):
        return np.median(np.array([v for _, v in self.buf]), axis=0)
