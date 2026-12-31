"""Turn on the spot: a full circle each way, timed from the shoulders.

Shoulder width shrinks to nothing side on, flips left-for-right facing away, and comes back.
The nose says which way they're side on: a full circle shows one side, then the other, while
turning halfway and coming back shows the same side twice.

Quick turners don't wait for "Go!" and don't stop perfectly square, so the turn counts from the
moment Renou has asked for it, and it's over once they're facing Renou again and have stopped.

The camera software sometimes mistakes a back for a front. Then there's no flip, and the
turn is reported as not timed rather than guessed."""
import math

import config as C
import lines as L
import pose as P
from .base import Exercise


def degrees(turned):
    """How far from facing Renou, 0-180."""
    return math.degrees(math.acos(min(max(turned, -1.0), 1.0)))


class TurnOnTheSpot(Exercise):
    name, title = "turn", "Turn on the spot"
    intro = L.TURN
    not_ready = L.STAND_FACING
    go = None
    upright = True
    SIDES = ("right", "left")

    def __init__(self, cal):
        super().__init__(cal)
        self.times = {}
        self.hud.unit = "seconds"
        self._new_turn()

    def _new_turn(self):
        self.sub = "tell"              # (rest ->) tell -> wait -> turning -> (lost)
        self.go_t = self.lost_at = self.asked = None
        self.early = False             # set off before "Go!"
        self.square = 1.0              # how squarely they stand before they set off
        self.still = P.Still(C.TURN_STILL_S)
        self._not_begun()
        self.hud.live = {}

    def _not_begun(self):
        self.start = None
        self.side_on = self.away = False
        self.first = self.after = None # which way the nose pointed, side on: at first, and after their back was seen
        self.stopped = P.Still(C.TURN_STOP_S)

    def redo(self):
        self._new_turn()
        return True

    def moving_since(self):
        return self.go_t if self.sub in ("turning", "lost") else None

    def turned(self, kp):
        """As in base.py, but stepping nearer or further while turning makes no difference."""
        turned, torso = super().turned(kp), P.torso_length(kp)
        return turned * self.cal.front_torso / torso if turned is not None and torso else None

    def in_position(self, kp):
        return self.standing(kp) and self.facing_me(kp)

    def joints(self, kp):
        # Shoulders overlap side on, so only count the person being in view at all
        return kp is not None

    def run(self, frame, speaking):
        t, turned = frame.t, self.turned(frame.kp)
        side = self.SIDES[len(self.times)]
        self.hud.live["side"] = side
        if self.sub == "rest":         # an inner ear takes longer to stop than the feet do
            self.hud.caption, self.hud.hint, self.hud.big, self.hud.unit = L.TURN_REST_NOW, "", "", ""
            self.rested = t if self.rested is None else self.rested
            self.sub = "tell" if t - self.rested >= C.TURN_REST_S else "rest"
        elif self.sub == "tell":
            self.say(L.TURN_SIDE[side])
            self.hud.caption, self.hud.big, self.hud.unit = L.TURN_NOW[side], "", "seconds"
            self.hud.hint = "No hurry"
            self.sub = "wait"
        elif self.sub == "wait":
            self._turning(t, turned, frame.kp)
            if self.sub == "wait" and self.side_on:
                self.sub, self.go_t, self.early = "turning", t, True      # on their way: "Go!" would only confuse
            elif self.sub == "wait" and not speaking and self.in_position(frame.kp):
                self.say(L.GO)
                self.sub, self.go_t = "turning", t
            elif speaking or self.asked is None:
                self.asked = t
            elif t - self.asked > C.REPROMPT_S:
                self.nag(self.not_ready)
                self.asked = t
        elif self.sub == "lost":
            if t - self.lost_at > C.TURN_PAUSE_S and self.facing_me(frame.kp):
                self._record(None)
        else:
            self._turning(t, turned, frame.kp)
            if self.sub == "turning" and t - (self.start or self.go_t) > C.TURN_MAX_S:
                self._record(None)

    def _angle(self, turned):
        """Roughly how far round they are, 0-360, for the dial only."""
        part = degrees(turned)
        # Past the back the shoulders open up again, so the angle has to keep climbing
        so_far = self.hud.live.get("angle", 0.0)
        return round(max(so_far, 360 - part if self.away and so_far > 150 else part), 1)

    def _turning(self, t, turned, kp):
        if self.start is not None and self.sub == "turning":
            self.hud.big = f"{t - self.start:.0f}"
        if turned is None:
            return
        # Not everyone stands perfectly square. Only before "Go!": after it, a pause is part of the turn
        if self.sub == "wait" and turned >= C.TURN_END and self.still.update(t, [turned], C.TURN_STILL_TOL):
            self.square = min(float(self.still.median()[0]), 1.0)
            self.start = None
        if self.side_on and turned >= C.TURN_END:
            stopped = self.stopped.update(t, [turned], C.TURN_STILL_TOL)
            if turned < C.TURN_EDGE and not stopped:
                return
            if not self._all_the_way() and self.early:       # only looked round while Renou was talking
                self.sub, self.go_t, self.early = "wait", None, False
                self.hud.live.pop("angle", None)
                self.hud.big = ""
                self._not_begun()
            elif not self._all_the_way():
                self.sub, self.lost_at = "lost", t
            elif turned >= C.TURN_EDGE:
                self._record(self._full_circle(t, math.degrees(math.acos(C.TURN_EDGE))))
            else:                      # they've finished, just not quite square
                self._record(self._full_circle(self.stopped.buf[0][0], 0.0))
            return
        self.stopped.reset()
        if not self.side_on and turned >= C.TURN_EDGE * self.square:
            self.start = None          # hasn't really begun
            return
        if self.start is None:
            self.start = t
        self.side_on = self.side_on or turned < 0.3
        self.away = self.away or turned < C.TURN_AWAY
        if abs(turned) < -C.TURN_AWAY and P.seen(kp, P.NOSE):
            nose = (kp[P.NOSE, 0] - P.shoulder(kp)[0]) / P.torso_length(kp)
            if abs(nose) > C.TURN_NOSE:
                if self.first is None:
                    self.first = nose > 0
                elif self.away or (nose > 0) != self.first:      # so quick that their back was never seen
                    self.after = nose > 0
        if self.sub == "turning":
            self.hud.live["angle"] = self._angle(turned)

    def _all_the_way(self):
        """Both sides were seen, or at least their back. The same side again means they came back the way they went."""
        if self.after is None:
            return self.away
        return self.after != self.first

    def _full_circle(self, end, short):
        """Seconds for the whole circle. The clock only sees the part between setting off and `end`; `short` is what
        was left to turn by then."""
        missed = degrees(C.TURN_EDGE * self.square) - degrees(self.square) + short
        return round((end - self.start) * 360 / (360 - missed), 1)

    def _record(self, seconds):
        self.times[self.SIDES[len(self.times)]] = seconds
        self.hud.big = "" if seconds is None else f"{seconds:.1f}"
        if len(self.times) < 2:
            self.say(L.TURN_REST if seconds is not None else L.TURN_MISSED)
            self._new_turn()
            self.sub, self.rested = "rest", None
            return
        timed = any(v is not None for v in self.times.values())
        self.finish(dict(self.times), L.TURN_DONE if timed else L.TURN_UNTIMED, complete=timed)
