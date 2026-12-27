"""2-minute step test, and the optional dual-task march that uses the same counters.

Knees in view: count knee lifts to the target height. Knees out of view: count the trunk
swaying from side to side, one left-right swing per right step. Sway can't show how high the
knees go, so that number is only ever an estimate."""
import math

import config as C
import pose as P
from .base import Exercise, plural


class KneeCounter:
    """Right knee up past `up_at`, then back below `down_at` = 1 step.
    Height is measured from the hip, so drifting about or stepping closer matters less."""

    def __init__(self, thigh, up_at, down_at):
        self.thigh, self.up_at, self.down_at = thigh, up_at, down_at
        self.count = 0
        self.up = False

    def update(self, kp):
        if self.thigh is None or not P.seen(kp, P.R_HIP, P.R_KNEE):
            return
        lift = 1 - (kp[P.R_KNEE, 1] - kp[P.R_HIP, 1]) / self.thigh
        if not self.up and lift >= self.up_at:
            self.up = True
        elif self.up and lift <= self.down_at:
            self.up = False
            self.count += 1


class SwayCounter:
    """One swing of the trunk to each side = 1 step with the right leg.

    A swing is measured from one turning point to the next, not from a centre line, so
    slowly drifting sideways neither adds steps nor hides them."""

    def __init__(self, torso):
        self.torso = torso
        self.count = 0
        self.x = self.t = self.turn = self.last = None
        self.way = 0                   # 1 moving right across the picture, -1 left
        self.swing = 0.0               # typical size of a swing, for this person

    def update(self, t, kp):
        if not P.upper_seen(kp):
            return
        x = (P.shoulder(kp)[0] + P.hip(kp)[0]) / 2 / self.torso
        if self.x is None:
            self.x = self.turn = x
            self.t = t
            return
        dt, self.t = t - self.t, t
        self.x += (x - self.x) * (1 - math.exp(-dt / C.SWAY_SMOOTH_S))
        moved = self.x - self.turn     # since the furthest point of the last swing
        if self.way and moved * self.way > 0:
            self.turn = self.x         # still going the same way
            return
        if abs(moved) < max(C.SWAY_MIN, C.SWAY_SHARE * self.swing):
            return
        self.swing = abs(moved) if not self.swing else 0.8 * self.swing + 0.2 * abs(moved)
        self.way = 1 if moved > 0 else -1
        self.turn = self.x
        if self.way == 1 and (self.last is None or t - self.last >= C.SWAY_MIN_PERIOD_S):
            self.count += 1
            self.last = t


class _March(Exercise):
    not_ready = "Please stand and face me"
    trust = "low"                      # sway only
    up_at, down_at = C.KNEE_UP_AT, C.KNEE_DOWN_AT

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.unit = "steps"
        self._new_counters()

    def _new_counters(self):
        self.knee = KneeCounter(self.cal.thigh, self.up_at, self.down_at)
        self.sway = SwayCounter(self.cal.front_torso)

    def legs(self, kp):
        return self.cal.thigh is not None and P.knees_seen(kp)

    def finish(self, result, line):
        if self.evidence.full_body:
            self.trust = "medium"      # knees were counted directly
        super().finish(result, line)

    def in_position(self, kp):
        return self.standing(kp) and self.facing_me(kp)

    def count(self):
        return (self.knee if self.evidence.full_body else self.sway).count

    def march(self, frame):
        """Both counters run all the time; which one to believe is settled by what was seen."""
        self.knee.update(frame.kp)
        self.sway.update(frame.t, frame.kp)
        knees = self.evidence.full_body
        self.hud.about = not knees
        self.hud.big = str(self.count())
        self.hud.guide_y = (float(frame.kp[P.R_HIP, 1] + (1 - self.up_at) * self.cal.thigh)
                            if knees and P.seen(frame.kp, P.R_HIP) else None)


class StepTest(_March):
    name, title = "step_test", "Step test"
    intro = ("Step test. Please stand facing me. When I say go, march on the spot for two minutes, lifting each knee "
             "about halfway to your hip. You can slow down or rest, and hold on to something if you need to.")

    def __init__(self, cal):
        super().__init__(cal)
        self.halfway_said = False

    def run(self, frame, speaking):
        left = C.STEP_S - (frame.t - self.t0)
        if left <= 0:
            n, about = self.count(), "" if self.evidence.full_body else "about "
            self.finish({"steps": n}, f"Time. You did {about}{plural(n, 'step')}. Great work.")
            return
        self.march(frame)
        if not self.halfway_said and left <= C.STEP_S / 2:
            self.say("Halfway there.")
            self.halfway_said = True
        self.hud.caption = ("March on the spot, knees up to the line" if self.hud.guide_y
                            else "March on the spot, knees up")
        self.hud.hint = self.hud.clock = f"{int(left) // 60}:{int(left) % 60:02d} left"
        self.hud.progress = 1 - left / C.STEP_S


class DualTaskMarch(_March):
    """March normally, then while counting back by 3s. The result is the change in pace."""
    name, title = "dual_task", "March and count"
    intro = "Now an easy march on the spot, facing me, at your own pace. Start when I say go."
    up_at, down_at = C.DUAL_KNEE_UP_AT, C.DUAL_KNEE_DOWN_AT

    def __init__(self, cal):
        super().__init__(cal)
        self.part = 0
        self.counts = []               # (knee, sway) for each half
        self.waiting = False

    def run(self, frame, speaking):
        if self.waiting:               # between the two halves
            if not speaking:
                self.say("Go!")
                self.t0, self.waiting = frame.t, False
            return
        left = C.DUAL_S - (frame.t - self.t0)
        if left > 0:
            self.march(frame)
            self.hud.guide_y = None    # any comfortable height will do here
            self.hud.caption = ("March and count back by threes, out loud" if self.part
                                else "March at your own pace")
            self.hud.hint = plural(int(left) + 1, "second") + " left"
            self.hud.clock = f"{int(left) + 1} s left"
            self.hud.progress = 1 - left / C.DUAL_S
            return
        self.counts.append((self.knee.count, self.sway.count))
        if self.part == 0:
            self.part, self.waiting = 1, True
            self._new_counters()
            text = (f"Good. Now do the same again, and count back by threes from {C.DUAL_START_NUMBER}, out loud. "
                    "Ready?")
            self.say(text)
            self.hud.caption, self.hud.big, self.hud.progress, self.hud.hint = text, "", None, ""
            self.hud.clock = ""
            return
        which = 0 if self.evidence.full_body else 1      # the same method for both halves
        plain, dual = (round(c[which] * 60 / C.DUAL_S, 1) for c in self.counts)
        change = round(100 * (dual - plain) / plain) if plain else None
        self.finish({"steps_per_min": plain, "steps_per_min_counting": dual, "change_percent": change},
                    "And stop. Thank you, that's a tricky one.")
