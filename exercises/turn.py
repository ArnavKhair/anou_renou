"""Turn on the spot: a full circle each way, timed from the shoulders.

Shoulder width shrinks to nothing side on, flips left-for-right facing away, and comes back.
The camera software sometimes mistakes a back for a front. Then there's no flip, and the
turn is reported as not timed rather than guessed."""
import math

import config as C
from .base import Exercise

# The clock can only see the turn between the two TURN_EDGE angles; scale up to the full circle
FULL_CIRCLE = 360 / (360 - 2 * math.degrees(math.acos(C.TURN_EDGE)))


class TurnOnTheSpot(Exercise):
    name, title = "turn", "Turn on the spot"
    intro = ("Turning. Stand facing me with your helper right beside you. You'll turn in a full circle "
             "on the spot, at a comfortable pace, until you face me again. Please skip this one if turning makes "
             "you dizzy.")
    not_ready = "Please stand and face me"
    go = None
    SIDES = ("right", "left")

    def __init__(self, cal):
        super().__init__(cal)
        self.times = {}
        self.hud.unit = "seconds"
        self._new_turn()

    def _new_turn(self):
        self.sub = "tell"              # tell -> wait -> turning -> (lost)
        self.go_t = self.start = self.lost_at = None
        self.side_on = self.away = False
        self.hud.live = {}

    def in_position(self, kp):
        return self.standing(kp) and self.facing_me(kp)

    def joints(self, kp):
        # Shoulders overlap side on, so only count the person being in view at all
        return kp is not None

    def run(self, frame, speaking):
        t, turned = frame.t, self.turned(frame.kp)
        side = self.SIDES[len(self.times)]
        self.hud.live["side"] = side
        if self.sub == "tell":
            self.say(f"Turn to your {side}, all the way round. Ready?")
            self.hud.caption, self.hud.big = f"Turn to your {side}, all the way round", ""
            self.hud.hint = "Helper: stay close"
            self.sub = "wait"
        elif self.sub == "wait":
            if not speaking and self.in_position(frame.kp):
                self.say("Go!")
                self.sub, self.go_t = "turning", t
        elif self.sub == "lost":
            if t - self.lost_at > C.TURN_PAUSE_S and self.facing_me(frame.kp):
                self._record(None)
        else:
            self._turning(t, turned)

    def _angle(self, turned):
        """Roughly how far round they are, 0-360, for the dial only."""
        part = math.degrees(math.acos(min(max(turned, -1.0), 1.0)))
        # Past the back the shoulders open up again, so the angle has to keep climbing
        so_far = self.hud.live.get("angle", 0.0)
        return round(max(so_far, 360 - part if self.away and so_far > 150 else part), 1)

    def _turning(self, t, turned):
        if self.start is not None:
            self.hud.big = f"{t - self.start:.0f}"
        if t - self.go_t > C.TURN_MAX_S:
            self._record(None)
            return
        if turned is None:
            return
        if turned >= C.TURN_EDGE:
            if self.away:
                self._record(round((t - self.start) * FULL_CIRCLE, 1))
            elif self.side_on:         # back to full width without ever flipping
                self.sub, self.lost_at = "lost", t
            else:
                self.start = None      # hasn't really begun
            return
        if self.start is None:
            self.start = t
        self.side_on = self.side_on or turned < 0.3
        self.away = self.away or turned < C.TURN_AWAY
        self.hud.live["angle"] = self._angle(turned)

    def _record(self, seconds):
        self.times[self.SIDES[len(self.times)]] = seconds
        self.hud.big = "" if seconds is None else f"{seconds:.1f}"
        if len(self.times) < 2:
            self.say("Good. Take a moment." if seconds is not None else "I couldn't time that one, and that's fine.")
            self._new_turn()
            return
        timed = any(v is not None for v in self.times.values())
        self.finish(dict(self.times), "Well done. That's the turning finished." if timed
                    else "Well done. I couldn't time those, so we'll leave them out.")
