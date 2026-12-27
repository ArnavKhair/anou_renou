"""The tracked body stays put when the pose model has a bad moment, and still follows real movement."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pose as P  # noqa: E402
from steady import Steady  # noqa: E402

TORSO = 0.25
AT = {P.L_SHOULDER: (.95, .30), P.R_SHOULDER: (.80, .30), P.L_ELBOW: (1.0, .42), P.R_ELBOW: (.75, .42),
      P.L_WRIST: (1.02, .54), P.R_WRIST: (.73, .54), P.L_HIP: (.92, .55), P.R_HIP: (.83, .55),
      P.L_KNEE: (.93, .72), P.R_KNEE: (.82, .72), P.L_ANKLE: (.93, .90), P.R_ANKLE: (.82, .90),
      P.L_HEEL: (.93, .92), P.R_HEEL: (.82, .92), P.L_TOE: (.95, .93), P.R_TOE: (.80, .93)}


def body():
    kp = np.zeros((33, 3))
    kp[:, :2] = .87, .2
    kp[:, 2] = .95
    for i, xy in AT.items():
        kp[i, :2] = xy
    return kp


def run(change, n=90, noise=0.0):
    """Feed it n pictures at 30 a second. `change(kp, i)` spoils or moves picture i. Returns what came out."""
    steady, rng, out = Steady(), np.random.default_rng(1), []
    for i in range(n):
        kp = body()
        kp[:, :2] += rng.normal(0, noise, (33, 2))
        change(kp, i)
        out.append(steady(i / 30, kp))
    return np.array(out)


def moved(out, joint):
    """Furthest it got from where it belongs, in torso-lengths."""
    return np.linalg.norm(out[:, joint, :2] - AT[joint], axis=1).max() / TORSO


def test_a_joint_landing_elsewhere_for_a_moment_is_ignored():
    def spoil(kp, i):
        if i in (40, 41, 60):
            kp[P.L_WRIST, :2] += .3, .2
    assert moved(run(spoil), P.L_WRIST) < .05


def test_left_and_right_legs_swapping_is_put_right():
    def spoil(kp, i):
        if 40 <= i < 45:
            legs = [P.L_KNEE, P.L_ANKLE, P.L_HEEL, P.L_TOE, P.R_KNEE, P.R_ANKLE, P.R_HEEL, P.R_TOE]
            kp[legs] = kp[legs[4:] + legs[:4]]
    out = run(spoil)
    assert max(moved(out, j) for j in (P.L_KNEE, P.R_KNEE, P.L_ANKLE, P.R_ANKLE)) < .05


def test_a_joint_lost_for_a_moment_stays_and_one_really_gone_goes():
    def spoil(kp, i):
        kp[P.R_ANKLE, 2] = .1 if 40 <= i < 44 or i >= 60 else .95
    seen = run(spoil)[:, P.R_ANKLE, 2] >= .5
    assert seen[:60].all() and not seen[75:].any()


def test_real_movement_is_followed():
    """An arm lifted from the side to overhead in a second."""
    def lift(kp, i):
        a = np.pi * np.clip((i - 30) / 30, 0, 1)
        for joint, r in ((P.L_ELBOW, .12), (P.L_WRIST, .24)):
            kp[joint, :2] = .95 + r * np.sin(a), .30 + r * np.cos(a)
        truth.append(kp[P.L_WRIST, :2].copy())
    truth = []
    out = run(lift)[:, P.L_WRIST, :2]
    behind = np.linalg.norm(out - truth, axis=1) / TORSO
    assert behind.max() < .35 and behind[-1] < .02


def test_a_real_sudden_move_is_believed_within_a_few_pictures():
    def jump(kp, i):
        if i >= 45:
            kp[:, 0] += .4
    out = run(jump)
    assert abs(out[60, P.L_WRIST, 0] - (AT[P.L_WRIST][0] + .4)) < .05 * TORSO


def test_standing_still_looks_still():
    out = run(lambda kp, i: None, n=150, noise=.004)[60:]
    for joint in (P.L_WRIST, P.L_HIP, P.L_ANKLE):
        shake = np.abs(np.diff(out[:, joint, :2], axis=0)).mean()
        assert shake < .3 * .004


def test_turning_round_still_swaps_the_shoulders():
    """Left and right shoulders really do change places when someone turns: that times the turn."""
    def turn(kp, i):
        c = np.cos(np.pi * np.clip((i - 30) / 60, 0, 1))
        kp[list(AT), 0] = .875 + (kp[list(AT), 0] - .875) * c
    out = run(turn, n=110)
    assert out[20, P.L_SHOULDER, 0] > out[20, P.R_SHOULDER, 0]
    assert out[-1, P.L_SHOULDER, 0] < out[-1, P.R_SHOULDER, 0] - .5 * .15
