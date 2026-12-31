"""30-second chair stand. One stand = hips pass 70% of the way up; they must drop
below 30% before the next one counts."""
import math

import config as C
import lines as L
import pose as P
from .base import Exercise, plural


class StandCounter:
    """Counts stands from rise (0 seated, 1 standing). Shared by both chair tests."""

    def __init__(self):
        self.count = 0
        self.armed = True          # has been low enough for the next stand to count
        self.rise = 0.0
        self.up_t, self.down_s = None, 9.0         # when they were last nearly up, and how long sitting down took

    def update(self, rise, t=None):
        """True on the frame a stand is counted."""
        if rise is None:
            return False
        self.rise = rise
        if t is not None and rise >= 0.85:
            self.up_t = t
        elif t is not None and not self.armed and rise < C.STAND_DOWN_AT:
            self.down_s = 9.0 if self.up_t is None else t - self.up_t
        if self.armed and rise > C.STAND_UP_AT:
            self.count += 1
            self.armed = False
            return True
        if not self.armed and rise < C.STAND_DOWN_AT:
            self.armed = True
        return False


class ChairExercise(Exercise):
    uses = "chair"
    needs_chair = True
    steady_helps = True
    not_ready = L.CHAIR_SIT

    def legs(self, kp):
        return P.feet_seen(kp)

    def in_position(self, kp):
        return kp is not None and self.seated(kp)


class ChairStand(ChairExercise):
    name, title = "chair_stand", "Stand and sit"
    intro = L.CHAIR

    def __init__(self, cal):
        super().__init__(cal)
        self.counter = StandCounter()
        self.straight = 0          # stands with a straight knee at the top (side on, legs in view)
        self.knee_peak = 0.0
        self.hud.unit = "stands"

    def run(self, frame, speaking):
        c = self.counter
        left = C.CHAIR_S - (frame.t - self.t0)
        if left <= 0:
            rise = self.cal.rise(frame.kp)
            # STEADI: more than halfway up when time runs out counts as a full stand
            if c.armed and (c.rise if rise is None else rise) > C.STAND_HALFWAY:
                c.count += 1
            self.straight += self.knee_peak >= C.STRAIGHT_KNEE
            result = {"count": c.count, "discuss": c.count == 0}
            if self.coach.told:
                result["cues"] = dict(self.coach.told)
            if self.view == "side" and self.evidence.full_body:
                result["straight_knee_stands"] = min(self.straight, c.count)
            self.hud.big = str(c.count)
            self.finish(result, L.chair_done(c.count), complete=c.count > 0)
            return
        was_up, before = not c.armed, c.count
        c.update(self.cal.rise(frame.kp), frame.t)
        if was_up and c.armed and self.cal.practice:           # a check-up only measures
            self.coach.rep(frame.t, {"plop": c.down_s < C.SIT_DROP_S}, speaking or left < 11)
        if c.count > before and not speaking and left > 11 and c.count != 5:
            self.say(L.count(c.count))
        if not c.armed:
            self.knee_peak = max(self.knee_peak, P.knee_angle(frame.kp) or 0.0)
        elif was_up:
            self.straight += self.knee_peak >= C.STRAIGHT_KNEE
            self.knee_peak = 0.0
        if c.count == 0 and left < C.CHAIR_S - 8:
            self.cheer(L.CHAIR_WAITING)
        elif c.count == 5:
            self.cheer(L.CHAIR_CHEER)
        if left <= 10.5:
            self.cheer(L.CHAIR_LAST)
        self.hud.live = {"rise": round(c.rise, 3), "goal": C.STAND_UP_AT, "reached": not c.armed}
        self.hud.clock = f"{math.ceil(left)} s left"
        self.hud.big = str(c.count)
        self.hud.caption = self.coach.caption(frame.t, L.CHAIR_NOW)
        self.hud.hint = plural(int(left) + 1, "second") + " left"
        self.hud.progress = 1 - left / C.CHAIR_S
