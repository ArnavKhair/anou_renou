"""Five times sit-to-stand: "Go" to the top of the fifth stand. Needs only a chair, so it
stands in for Up and Go where there's no room to walk 3 m."""
import config as C
from .base import plural
from .chair_stand import ChairExercise, StandCounter


class FiveStand(ChairExercise):
    name, title = "five_stand", "Five stands"
    intro = ("Five stands. Cross your arms over your chest again. When I say go, stand up and sit down "
             "five times, as quickly as feels safe.")

    def __init__(self, cal):
        super().__init__(cal)
        self.counter = StandCounter()
        self.fifth_at = None
        self.hud.unit = "of 5"

    def run(self, frame, speaking):
        elapsed = frame.t - self.t0
        rise = self.cal.rise(frame.kp)
        self.counter.update(rise)
        n = self.counter.count
        self.hud.live = {"rise": round(self.counter.rise, 3), "goal": C.STAND_UP_AT, "reached": not self.counter.armed}
        self.hud.clock = f"{elapsed:.0f} s"
        self.hud.big = str(n)
        self.hud.caption = "Stand up fully, then sit back down"
        self.hud.hint = f"{elapsed:.0f} seconds"
        self.hud.progress = min(n / 5, 1.0)
        if n >= 5:
            if self.fifth_at is None:
                self.fifth_at = elapsed
            # Normally ends near the top. If they stop short of it, use when the fifth one counted
            at_top = rise is not None and rise >= C.FIVE_END_AT
            if at_top or elapsed - self.fifth_at > 1.0:
                seconds = round(elapsed if at_top else self.fifth_at, 1)
                self.finish({"seconds": seconds, "count": 5, "discuss": seconds > C.FIVE_FLAG_S},
                            f"That's five, in {seconds:.1f} seconds. Well done. Have a rest.")
        elif elapsed > C.FIVE_MAX_S:
            self.finish({"seconds": None, "count": n, "discuss": False},
                        f"Let's leave it there. You did {plural(n, 'stand')}. Have a rest.")
