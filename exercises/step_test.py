"""1-minute step test, and the optional dual-task march that uses the same counters.

Knees in view: count knee lifts to the target height. Knees out of view: count the trunk
swaying from side to side, one left-right swing per right step. Sway can't show how high the
knees go, so that number is only ever an estimate."""
import math

import config as C
import lines as L
import pose as P
from .base import Evidence, Exercise, plural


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

    def judged(self, result):
        if self.evidence.full_body:
            self.trust = "medium"      # knees were counted directly
        return super().judged(result)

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
    """One minute. After a good one Renou asks if they'd like another; no answer means no. The first minute is the result
    either way, so that sessions can be compared, and it's kept from the moment it ends, whatever happens next."""
    name, title = "step_test", "March on the spot"
    intro = L.STEPS
    seconds = C.STEP_S
    line = True                        # knees to a line, if they can be seen

    def __init__(self, cal):
        super().__init__(cal)
        self.first = None              # (result, evidence) of the first minute
        self.since = self.asked = None # when the question began, and when it was last being said
        self.more = False              # the answer
        self.lead = L.STEPS_MORE       # what comes before "Ready?"

    @property
    def banked(self):
        return self.first is not None

    def on_key(self, key, t):
        if self.phase == "ask" and key in ("space", "skip") and self.since is not None and t - self.since > 0.7:
            self.more, self.phase = key == "space", "answered"       # not a press that was meant for the march

    def update(self, frame, speaking):
        if self.phase == "ask":
            self.since = frame.t if self.since is None else self.since
            if speaking or self.asked is None:
                self.asked = frame.t
            waited = frame.t - self.asked
            self.hud.progress = min(waited / C.STEP_MORE_WAIT_S, 1.0)
            if waited >= C.STEP_MORE_WAIT_S:
                self._close(L.STEPS_ENOUGH)
        elif self.phase == "answered":
            if self.more:
                self._another()
            else:
                self._close(L.STEPS_ENOUGH)
        else:
            super().update(frame, speaking)

    def redo(self):
        """Only what came after the first minute: the question again, or the second minute again."""
        if not self.banked:
            return False
        if self.phase == "ask":
            self._ask()
        elif self.phase != "outro":
            self.more, self.lead, self.phase = True, "", "answered"
        return True

    def _ask(self):
        self.say(L.STEPS_ASK)
        self.phase, self.since, self.asked = "ask", None, None
        self.hud.caption, self.hud.hint, self.hud.clock = L.STEPS_ASK, "", ""
        self.hud.progress, self.hud.guide_y, self.hud.legs = 0.0, None, False

    def _another(self):
        self.say(f"{self.lead} {L.READY}".strip())
        self._new_counters()
        self.evidence, self.cheered = Evidence(), set()
        self.hud.big, self.hud.progress = "", None
        self.phase = "ready"

    def _close(self, line, more=None):
        result, self.evidence = self.first         # judged by the minute that counts
        if more is not None:
            result = {**result, "more_steps": more, "more_seconds": self.seconds}
        self.finish(result, line)

    def run(self, frame, speaking):
        left = self.seconds - (frame.t - self.t0)
        if left <= 0:
            n = self.count()
            if self.banked:
                self._close(L.steps_done(n, False, again=True), more=n)
                return
            result = {"steps": n}
            if self.line:              # it used to be 2 minutes, so the length is kept with the count
                result["seconds"] = self.seconds
            line = L.steps_done(n, not self.evidence.full_body)
            if self.line and n >= C.STEP_MORE_MIN:
                self.first, self.result = (result, self.evidence), self.judged(result)
                self.say(line)
                self._ask()
            else:
                self.finish(result, line)
            return
        self.march(frame)
        if not self.line:
            self.hud.guide_y = None
        for at, line in L.STEPS_CHEERS.items():
            if at - 1 < left <= at < self.seconds:
                self.cheer(line)
        self.hud.caption = L.STEPS_LINE if self.hud.guide_y else L.STEPS_NOW
        self.hud.hint = self.hud.clock = f"{int(left) // 60}:{int(left) % 60:02d} left"
        self.hud.progress = 1 - left / self.seconds


class ShortMarch(StepTest):
    """Under a minute, a hand on the chair, knees as high as is comfortable."""
    name, title = "short_march", "Easy march"
    intro = L.MARCH
    seconds, line = C.SHORT_MARCH_S, False
    can_hold = needs_chair = True
    up_at, down_at = C.DUAL_KNEE_UP_AT, C.DUAL_KNEE_DOWN_AT


class DualTaskMarch(_March):
    """March normally, then while counting back by 3s. The result is the change in pace."""
    name, title = "dual_task", "March and count"
    intro = L.DUAL
    up_at, down_at = C.DUAL_KNEE_UP_AT, C.DUAL_KNEE_DOWN_AT

    def __init__(self, cal):
        super().__init__(cal)
        self.part = 0
        self.counts = []               # (knee, sway) for each half
        self.waiting = False

    def run(self, frame, speaking):
        if self.waiting:               # between the two halves
            if not speaking:
                self.say(L.GO)
                self.t0, self.waiting = frame.t, False
            return
        left = C.DUAL_S - (frame.t - self.t0)
        if left > 0:
            self.march(frame)
            self.hud.guide_y = None    # any comfortable height will do here
            self.hud.caption = L.DUAL_COUNT_NOW if self.part else L.DUAL_NOW
            self.hud.hint = plural(int(left) + 1, "second") + " left"
            self.hud.clock = f"{int(left) + 1} s left"
            self.hud.progress = 1 - left / C.DUAL_S
            return
        self.counts.append((self.knee.count, self.sway.count))
        if self.part == 0:
            self.part, self.waiting = 1, True
            self._new_counters()
            text = L.DUAL_COUNT
            self.say(text)
            self.hud.caption, self.hud.big, self.hud.progress, self.hud.hint = text, "", None, ""
            self.hud.clock = ""
            return
        which = 0 if self.evidence.full_body else 1      # the same method for both halves
        plain, dual = (round(c[which] * 60 / C.DUAL_S, 1) for c in self.counts)
        change = round(100 * (dual - plain) / plain) if plain else None
        self.finish({"steps_per_min": plain, "steps_per_min_counting": dual, "change_percent": change},
                    L.DUAL_DONE)
