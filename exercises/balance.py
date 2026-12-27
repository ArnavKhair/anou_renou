"""4-stage balance test. Each stance is held for 10 seconds; the next one only follows a
full hold.

A hold ends when the hips or shoulders shift suddenly, when the helper says "foot moved", or, with
the feet in view, when a foot moves. Renou can't tell which stance someone is in: with the
feet out of view it takes their word for it, and even in view half step and heel to toe look alike."""
import numpy as np

import config as C
import pose as P
from .base import Exercise

STANCES = [
    ("Feet together", "Stand with your feet side by side, touching."),
    ("Half step", "Move one foot forward, so its instep touches the big toe of your other foot."),
    ("Heel to toe", "Put one foot right in front of the other, heel touching toe."),
    ("One leg", "Stand on one foot. Lift the other one just off the floor."),
]
ONE_LEG = 3


class Balance(Exercise):
    name, title = "balance", "Balance"
    intro = ("Balance. Please stand facing me. We'll try four ways of standing, for ten seconds each. "
             "Keep your helper beside you. You can move your arms, but try not to move your feet.")
    not_ready = "Please stand and face me"
    go = None

    def __init__(self, cal):
        super().__init__(cal)
        self.stage = 0
        self.holds = []
        self.sways = []
        self.use_feet = None           # decided once at the start, so all four stances are judged alike
        self.seen_feet = []
        self.hud.unit = "seconds"
        self.still = P.Still(C.BALANCE_STILL_S)
        self._new_stance()

    def _new_stance(self):
        self.sub = "tell"              # tell -> settle -> hold
        self.told_at = None
        self.hold_t0 = None
        self.break_since = None
        self.last_seen = None
        self.trace = []
        self.helper_stop = False
        self.still.reset()

    def legs(self, kp):
        return P.feet_seen(kp)

    def in_position(self, kp):
        ok = self.standing(kp) and self.facing_me(kp)
        if ok:
            self.seen_feet.append(P.feet_seen(kp))
        return ok

    def on_key(self, key, t):
        if key == "foot" and self.sub == "hold":
            self.helper_stop = True

    @staticmethod
    def feet(kp):
        return kp[[P.L_ANKLE, P.R_ANKLE], :2] if P.feet_seen(kp) else None

    def run(self, frame, speaking):
        if self.use_feet is None:
            self.use_feet = bool(self.seen_feet) and np.mean(self.seen_feet) >= C.LEGS_SHARE
        label, how = STANCES[self.stage]
        kp = frame.kp if P.upper_seen(frame.kp) else None
        self.hud.live = {"stage": self.stage, "label": label, "sub": self.sub, "holds": self.holds}
        if self.sub == "tell":
            self.say(how)
            self.hud.caption, self.hud.big, self.hud.progress = how, "", None
            self.hud.hint = f"{label}: {self.stage + 1} of 4.   Helper: say 'foot moved' or press B if one does"
            self.sub = "settle"
        elif self.sub == "settle":
            self._settle(frame.t, kp, speaking)
        else:
            self._hold(frame.t, kp)

    def _settle(self, t, kp, speaking):
        if speaking:
            self.told_at = None
            return
        if self.told_at is None:
            self.told_at = t
        waited = t - self.told_at
        if waited > C.BALANCE_SETUP_MAX_S:
            self._end_hold(0.0)
            return
        if kp is None:
            self.still.reset()
            return
        torso = self.cal.front_torso
        feet = self.feet(kp) if self.use_feet else None
        watch = [P.hip(kp)]
        if feet is not None:
            if self.stage == ONE_LEG:
                if abs(feet[0, 1] - feet[1, 1]) <= C.FOOT_LIFTED * torso:
                    self.still.reset()
                    return
                watch.append(feet[int(np.argmax(feet[:, 1]))])      # the raised foot may wave about
            else:
                watch += [feet[0], feet[1]]
        if self.still.buf and len(self.still.buf[-1][1]) != 2 * len(watch):
            self.still.reset()         # the feet came into or went out of view
        if self.still.update(t, watch, C.BALANCE_STILL_TOL * torso) and waited >= C.BALANCE_GET_READY_S:
            self.ref_hip, self.ref_shoulder, self.ref_feet = P.hip(kp), P.shoulder(kp), feet
            self.hold_t0 = self.last_seen = t
            self.sub = "hold"
            self.say("Hold.")
            self.hud.caption = "Hold still"

    def _sway(self, kp):
        """[x, y] shift from where the hold began. Length 1 = the point where it breaks."""
        torso = self.cal.front_torso
        shifts = [(P.hip(kp) - self.ref_hip) / (C.HIP_SHIFT * torso),
                  (P.shoulder(kp) - self.ref_shoulder) / (C.SHOULDER_SHIFT * torso)]
        return [round(float(v), 3) for v in max(shifts, key=np.linalg.norm)]

    def _broken(self, kp):
        torso = self.cal.front_torso
        if P.dist(P.hip(kp), self.ref_hip) > C.HIP_SHIFT * torso:
            return True
        if P.dist(P.shoulder(kp), self.ref_shoulder) > C.SHOULDER_SHIFT * torso:
            return True
        feet = self.feet(kp)
        if self.ref_feet is None or feet is None:
            return False
        moved = np.linalg.norm(feet - self.ref_feet, axis=1)
        if self.stage == ONE_LEG:
            return (moved[int(np.argmax(self.ref_feet[:, 1]))] > C.ANKLE_MOVE * torso
                    or abs(feet[0, 1] - feet[1, 1]) < C.FOOT_DOWN * torso)
        return moved.max() > C.ANKLE_MOVE * torso

    def _hold(self, t, kp):
        held = t - self.hold_t0
        if self.helper_stop:
            self._end_hold(held)
            return
        if kp is None:
            if t - self.last_seen > C.BALANCE_LOST_S:
                self.say("I lost sight of you. Let's try that one again.")
                self._new_stance()
            return
        self.last_seen = t
        self.trace.append(P.shoulder(kp)[0])
        self.hud.live["sway"] = self._sway(kp)
        if self._broken(kp):
            if self.break_since is None:
                self.break_since = t
            if t - self.break_since >= C.BREAK_S:
                self._end_hold(self.break_since - self.hold_t0)
                return
        else:
            self.break_since = None
        # A wobble in the last moments still has to resolve before the hold counts as full
        if held >= C.HOLD_S and self.break_since is None:
            self._end_hold(C.HOLD_S)
            return
        self.hud.big = str(min(int(held) + 1, int(C.HOLD_S)))
        self.hud.progress = min(held / C.HOLD_S, 1.0)

    def _end_hold(self, seconds):
        seconds = round(min(seconds, C.HOLD_S), 1)
        self.holds.append(seconds)
        # Side-to-side spread of the shoulders, % of torso. Experimental: own baseline only
        self.sways.append(round(100 * float(np.std(self.trace)) / self.cal.front_torso, 1) if self.trace else None)
        if seconds >= C.HOLD_S and self.stage < ONE_LEG:
            self.say("Well done.")
            self.stage += 1
            self._new_stance()
            return
        passed = sum(h >= C.HOLD_S for h in self.holds)
        self.hud.big = ""
        # STEADI: not holding heel-to-toe for 10 s is the point worth raising
        self.finish({"holds": self.holds, "passed": passed, "sway": self.sways, "discuss": passed < 3},
                    "That's all four. Well done." if passed == 4 else "We'll stop there. Well done.")
