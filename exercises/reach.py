"""Functional reach: how far forward the hand goes without stepping. Side on to the camera.
Three tries, and the result is the mean of the last two."""
import numpy as np

import config as C
import pose as P
from .base import Exercise

ARMS = ((P.L_SHOULDER, P.L_WRIST), (P.R_SHOULDER, P.R_WRIST))


class FunctionalReach(Exercise):
    name, title, view = "reach", "Reach forward", "side"
    intro = ("Reaching. Please turn side on to me, standing up, with your helper beside you. Lift one arm straight "
             "out in front, level with your shoulder. When I say reach, lean forward and reach as far as you can "
             "without moving your feet, then come back up.")
    not_ready = "Please turn side on to me"
    go = None

    def __init__(self, cal):
        super().__init__(cal)
        self.tries = []
        self.redos = 0
        self.hud.unit = "cm" if cal.height_cm else "torsos"
        self._new_try("Now")

    def _new_try(self, lead=None):
        self.sub = "tell"              # tell -> arm -> reach
        self.lead = lead or "Good. Again,"
        self.still = P.Still(C.READY_HOLD_S)
        self.peak = P.HeldPeak(C.REACH_HOLD_S)
        self.stepped = False
        self.asked = None

    def legs(self, kp):
        return P.ankle(kp) is not None

    def joints(self, kp):
        return P.upper_seen(kp) and self.arm(kp) is not None

    def in_position(self, kp):
        turned = self.turned(kp)
        return self.standing(kp) and turned is not None and abs(turned) < C.REACH_SIDE_ON

    @staticmethod
    def arm(kp):
        """(shoulder, wrist) ids of whichever hand is further from its shoulder."""
        arms = [a for a in ARMS if P.seen(kp, *a)]
        return max(arms, key=lambda a: abs(kp[a[1], 0] - kp[a[0], 0])) if arms else None

    def _arm_out(self, kp):
        """The raised arm's ids if it's level and straight out in front, else None."""
        arm = self.arm(kp) if self.in_position(kp) else None
        if arm is None:
            return None
        out, drop = np.abs(kp[arm[1], :2] - kp[arm[0], :2]) / P.torso_length(kp)
        return arm if out > 0.6 and drop < 0.4 else None

    def run(self, frame, speaking):
        t, kp = frame.t, frame.kp
        self.hud.live = {"sub": self.sub, "tries": self.tries}
        if self.sub == "tell":
            self.say(f"{self.lead} hold your arm out in front.")
            self.hud.caption = "Arm straight out in front, level with your shoulder"
            self.hud.hint = f"Try {len(self.tries) + 1} of {C.REACH_TRIES}"
            self.hud.big = ""
            self.sub, self.asked = "arm", t
        elif self.sub == "arm":
            arm = None if speaking else self._arm_out(kp)
            if arm is None:
                self.still.reset()
                if not speaking and t - self.asked > C.REPROMPT_S:
                    self.waits = getattr(self, "waits", 0) + 1
                    if self.waits > 2:
                        self._finish()
                        return
                    self.say("Please stand side on to me, with one arm straight out in front.")
                    self.asked = t
                return
            if self.still.update(t, kp[arm[1], :2], C.CAL_STILL_TOL * P.torso_length(kp)):
                self.hand = arm[1]
                self.torso = P.torso_length(kp)
                self.from_x = float(self.still.median()[0])
                self.forward = np.sign(kp[arm[1], 0] - kp[arm[0], 0])
                self.hip_x = P.hip(kp)[0]
                foot = P.ankle(kp)
                self.foot_x = None if foot is None else foot[0]
                self.sub, self.asked = "reach", t
                self.say("Reach.")
                self.hud.caption = "Reach forward, keep your feet still, then come back"
        else:
            self._reach(t, kp)

    def _reach(self, t, kp):
        now = None
        if P.upper_seen(kp) and P.seen(kp, self.hand):
            now = (kp[self.hand, 0] - self.from_x) * self.forward / self.torso
            self.peak.update(t, now)
            foot = P.ankle(kp)
            hips = (P.hip(kp)[0] - self.hip_x) * self.forward / self.torso
            feet = 0 if foot is None or self.foot_x is None else (foot[0] - self.foot_x) * self.forward / self.torso
            if hips > C.REACH_STEP_HIP or feet > C.REACH_STEP_ANKLE:
                self.stepped = True
            self.hud.big = self._show(max(now, 0))
        best = self.peak.best or 0.0
        self.hud.live.update(now=0 if now is None else round(max(now, 0), 3), best=round(best, 3))
        back = now is not None and best > C.REACH_MIN and now < best * 0.3
        if not back and t - self.asked < C.REACH_MAX_S:
            return
        if self.stepped and self.redos < C.REACH_MAX_REDOS:
            self.redos += 1
            self._new_try("That may have been a step, so let's do that one again. Keep your feet still, and")
            return
        self.tries.append(None if self.stepped or best < C.REACH_MIN else best)
        if len(self.tries) < C.REACH_TRIES:
            self._new_try()
        else:
            self._finish()

    def _cm(self, torsos):
        return torsos * C.TORSO_PER_HEIGHT * self.cal.height_cm

    def _show(self, torsos):
        return f"{self._cm(torsos):.0f}" if self.cal.height_cm else f"{torsos:.1f}"

    def _finish(self):
        good = [x for x in self.tries if x is not None][-2:]
        mean = sum(good) / len(good) if good else None
        cm = round(self._cm(mean), 1) if good and self.cal.height_cm else None
        self.hud.big = self._show(mean) if good else ""
        self.finish({"torsos": None if mean is None else round(mean, 2), "cm": cm,
                     "tries": [None if x is None else round(x, 2) for x in self.tries],
                     "discuss": cm is not None and cm <= C.REACH_FLAG_CM},
                    "Well done. You can relax your arm." if good else "Let's leave that one there. You can relax.")
