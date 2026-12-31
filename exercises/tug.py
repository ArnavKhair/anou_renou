"""Timed Up and Go. The clock runs from "Go" to the first frame seated again, once the
person has really left the chair and come back. Side on, and needs a 3 m walk, which may
leave the picture."""
import config as C
import lines as L
import pose as P
from .chair_stand import ChairExercise


class TimedUpAndGo(ChairExercise):
    name, title = "tug", "Short walk"
    intro = L.TUG
    may_leave = True

    def __init__(self, cal):
        super().__init__(cal)
        self.stood = False
        self.away = False
        self.last_seen = None
        self.hud.unit = "seconds"

    def joints(self, kp):
        # Walking out of view is part of this test, so it doesn't count as poor tracking
        return kp is None or P.upper_seen(kp)

    def run(self, frame, speaking):
        elapsed = frame.t - self.t0
        self.hud.big = f"{elapsed:.0f}"
        h = P.hip(frame.kp)
        # Torso-lengths from the chair, None while out of view
        self.hud.live = {"from_chair": None if h is None else round(abs(h[0] - self.cal.chair_x) / self.cal.torso, 2),
                         "away": self.away}
        if h is None:
            # Out of view only counts as walking away if they had stood up first
            if self.stood and self.last_seen is not None and frame.t - self.last_seen > C.TUG_LOST_S:
                self.away = True
        else:
            self.last_seen = frame.t
            rise = self.cal.rise(frame.kp)
            far = abs(h[0] - self.cal.chair_x) >= C.TUG_AWAY * self.cal.torso
            if rise > C.STAND_UP_AT:
                self.stood = True
            if self.stood and far:
                self.away = True
            if self.away and not far and rise < C.TUG_SEATED_AT:
                seconds = round(elapsed, 1)
                self.hud.big = f"{seconds:.1f}"
                self.finish({"seconds": seconds, "discuss": seconds >= C.TUG_FLAG_S},
                            L.tug_done(seconds))
                return
        self.hud.caption = L.TUG_BACK if self.away else L.TUG_OUT
        if elapsed > C.TUG_MAX_S:
            self.finish({"seconds": None, "discuss": False}, L.TUG_STOPPED, complete=False)
