"""4-stage balance test. Each stance is held for 10 seconds; the next one only follows a
full hold.

A hold ends when the hips or shoulders shift suddenly, when the helper says "foot moved", or, with
the feet in view, when a foot moves. Renou can't tell which stance someone is in: with the
feet out of view it takes their word for it, and even in view half step and heel to toe look alike.

On one's own and in the everyday sessions there are three stances, not four: standing on one leg needs someone beside you. Holding heel to toe
is the point that matters for STEADI, and that's still there. The same three with a hand on the chair, but then
stopping short says nothing about STEADI."""
import numpy as np

import config as C
import lines as L
import pose as P
from .base import Exercise

LABELS = ["Feet together", "Half step", "Heel to toe", "One leg"]
ONE_LEG = 3


class Balance(Exercise):
    name, title = "balance", "Balance"
    intro = L.BALANCE
    not_ready = L.STAND_FACING
    go = None
    can_hold = upright = True
    go_word = "Hold"

    def __init__(self, cal):
        super().__init__(cal)
        self.stage = 0
        # One leg is only for a check-up with someone there. Having company doesn't make it safe to practise
        self.stances = 3 if cal.alone or cal.hold or cal.practice else 4
        if self.stances == 3:
            self.intro = self.hud.caption = L.pick(L.BALANCE, True, cal.hold, cal.chair)
        self.holds = []
        self.sways = []
        self.chair_used = False        # they may have held on, the second time
        self.tries = {}                # {stance: how many goes it took}, only where it took more than one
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
        self.told = set()              # how far along it is, said out loud: not everyone can read the dial
        self.hud.unit = "seconds"
        self.still.reset()

    def redo(self):
        if self.phase in ("ask", "outro"):
            return super().redo()
        self._new_stance()
        return True

    @property
    def banked(self):
        """Every hold so far still stands, so only this stance is done again."""
        return bool(self.holds)

    def again(self, line=""):
        """This stance once more. The better of the two counts, and it's noted that there were two."""
        self.tries[self.stage] = 2
        self.chair_used = self.cal.chair and not self.cal.hold and self.cal.practice       # Renou has just offered it, so it can't say they stood free
        self.hud.live, self.phase = {}, "running"
        self._new_stance()

    def moving_since(self):
        return self.hold_t0 if self.sub == "hold" else None

    def legs(self, kp):
        return P.feet_seen(kp)

    def in_position(self, kp):
        ok = self.standing(kp) and self.facing_me(kp)
        if ok:
            self.seen_feet.append(P.feet_seen(kp))
        return ok

    def on_key(self, key, t):
        super().on_key(key, t)
        if key == "foot" and self.sub == "hold":
            self.helper_stop = True

    @staticmethod
    def feet(kp):
        return kp[[P.L_ANKLE, P.R_ANKLE], :2] if P.feet_seen(kp) else None

    def run(self, frame, speaking):
        if self.use_feet is None:
            self.use_feet = bool(self.seen_feet) and np.mean(self.seen_feet) >= C.LEGS_SHARE
        label, how = LABELS[self.stage], L.STANCES[self.stage]
        kp = frame.kp if P.upper_seen(frame.kp) else None
        self.hud.live = {"stage": self.stage, "label": label, "sub": self.sub, "holds": self.holds}
        if self.sub == "tell":
            self.say(how)
            self.hud.caption, self.hud.big, self.hud.progress = how, "", None
            self.hud.hint = f"{label}: {self.stage + 1} of {self.stances}"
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
            self._end_hold(0.0, L.NEVER_STILL)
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
            self.sub, self.hud.unit = "hold", f"of {C.HOLD_S:g} s"
            self.say(L.HOLD)
            self.hud.caption = L.HOLD_NOW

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
            self._end_hold(held, L.STOPPED_FOOT)
            return
        if kp is None:
            if t - self.last_seen > C.BALANCE_LOST_S:
                self.say(L.LOST_YOU)
                self._new_stance()
            return
        self.last_seen = t
        self.trace.append(P.shoulder(kp)[0])
        self.hud.live["sway"] = self._sway(kp)
        if self._broken(kp):
            if self.break_since is None:
                self.break_since = t
            if t - self.break_since >= C.BREAK_S:
                self._end_hold(self.break_since - self.hold_t0, L.STOPPED_MOVED)
                return
        else:
            self.break_since = None
        # A wobble in the last moments still has to resolve before the hold counts as full
        if held >= C.HOLD_S and self.break_since is None:
            self._end_hold(C.HOLD_S)
            return
        for at, line in ((C.HOLD_S / 2, L.HOLD_HALF), (C.HOLD_S - 3, L.HOLD_NEARLY)):
            if held >= at and line not in self.told:
                self.told.add(line)
                self.say(line)
        self.hud.big = str(min(int(held) + 1, int(C.HOLD_S)))
        self.hud.progress = min(held / C.HOLD_S, 1.0)

    def _end_hold(self, seconds, why=""):
        # Rounded down, so that 9.96 can't turn into the full ten
        seconds = min(int(seconds * 10) / 10, C.HOLD_S)
        # Side-to-side spread of the shoulders, % of torso. Experimental: own baseline only
        sway = round(100 * float(np.std(self.trace)) / self.cal.front_torso, 1) if self.trace else None
        if self.stage == len(self.holds):
            self.holds.append(seconds)
            self.sways.append(sway)
        elif seconds > self.holds[self.stage]:
            self.holds[self.stage], self.sways[self.stage] = seconds, sway
        full = seconds >= C.HOLD_S
        self.hud.progress = seconds / C.HOLD_S
        self.hud.big, self.hud.unit = ("", "seconds") if full else (f"{seconds:g}", f"of {C.HOLD_S:g} s")
        passed = sum(h >= C.HOLD_S for h in self.holds)
        # STEADI: not holding heel-to-toe for 10 s is the point worth raising
        result = {"holds": list(self.holds), "passed": passed, "stances": self.stances, "sway": list(self.sways),
                  "discuss": passed < 3 and not self.cal.hold}
        if self.chair_used:
            result["chair_used"] = True
        if self.tries:
            result["tries"] = [self.tries.get(i, 1) for i in range(len(self.holds))]
        if full and self.stage < self.stances - 1:
            self.say(L.THERE_IT_IS if self.retried else L.HELD[self.stage % len(L.HELD)])
            self.stage += 1
            # The next one gets its own second go. Stopping now would keep what they've held up to here
            self.retried, self.complete = False, False
            self.result = self.judged({**result, "discuss": False, "partial": True})
            self._new_stance()
        elif full:
            self.finish(result, L.BALANCE_ALL)
        else:
            # What they managed first, then why the clock stopped
            line = why if why == L.NEVER_STILL else f"{L.held_for(seconds)} {why}"
            ask = L.pick(L.BALANCE_AGAIN_ASK, self.cal.alone, self.cal.hold, self.cal.chair)
            self.fall_short(result, line, ask, "Try again", L.BALANCE_STOP)
