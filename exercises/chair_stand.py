"""30-second chair stand. One stand = hips pass 70% of the way up; they must drop
below 30% before the next one counts."""
import config as C
import pose as P
from .base import Exercise, plural


class StandCounter:
    """Counts stands from rise (0 seated, 1 standing). Shared by both chair tests."""

    def __init__(self):
        self.count = 0
        self.armed = True          # has been low enough for the next stand to count
        self.rise = 0.0

    def update(self, rise):
        """True on the frame a stand is counted."""
        if rise is None:
            return False
        self.rise = rise
        if self.armed and rise > C.STAND_UP_AT:
            self.count += 1
            self.armed = False
            return True
        if not self.armed and rise < C.STAND_DOWN_AT:
            self.armed = True
        return False


class ChairExercise(Exercise):
    uses = "chair"
    steady_helps = True
    not_ready = "Please sit down so we can start"

    def legs(self, kp):
        return P.feet_seen(kp)

    def in_position(self, kp):
        return kp is not None and self.seated(kp)


class ChairStand(ChairExercise):
    name, title = "chair_stand", "Chair stand"
    intro = ("Chair stands. Cross your arms over your chest and keep your feet flat. "
             "When I say go, stand up fully, then sit back down, as many times as you can in 30 seconds. "
             "Stop any time you need to.")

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
            result = {"count": c.count}
            if self.view == "side" and self.evidence.full_body:
                result["straight_knee_stands"] = min(self.straight, c.count)
            self.hud.big = str(c.count)
            self.finish(result, f"Time. You did {plural(c.count, 'stand')}. Have a rest.")
            return
        was_up = not c.armed
        c.update(self.cal.rise(frame.kp))
        if not c.armed:
            self.knee_peak = max(self.knee_peak, P.knee_angle(frame.kp) or 0.0)
        elif was_up:
            self.straight += self.knee_peak >= C.STRAIGHT_KNEE
            self.knee_peak = 0.0
        self.hud.live = {"rise": round(c.rise, 3), "goal": C.STAND_UP_AT, "reached": not c.armed}
        self.hud.clock = f"{int(left) + 1} s left"
        self.hud.big = str(c.count)
        self.hud.caption = "Stand up fully, then sit back down"
        self.hud.hint = plural(int(left) + 1, "second") + " left"
        self.hud.progress = 1 - left / C.CHAIR_S
