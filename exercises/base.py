"""Shared shape of every step: intro -> listen -> ready -> running -> outro -> done.

A step only sees frames (keypoints + time) and whether Renou is talking. It never
touches the camera, the screen or the speaker, so the same code runs live, in the
simulator, on a recording, and with a depth camera later.

Every exercise works from the shoulders and hips. Legs are used when they're in view, and
the result says which it was and how far to trust it.
"""
from dataclasses import dataclass, field

import config as C
import lines as L
import pose as P


@dataclass
class Hud:
    """What the step wants on screen."""
    caption: str = ""              # the current instruction
    hint: str = ""                 # small live feedback
    big: str = ""                  # the counter
    unit: str = ""                 # word under the counter
    progress: float | None = None  # 0..1 bar
    guide_y: float | None = None   # target line across the feed, picture heights
    about: bool = False            # the counter is an estimate
    legs: bool = False             # legs are in view and adding detail
    clock: str = ""                # time left or taken, shown under the counter
    live: dict = field(default_factory=dict)   # what the sensing sees right now, for the gauges


class Step:
    name = ""
    title = ""
    view = "front"                 # how the person is asked to stand: "front" or "side"
    go_back = False                # set to repeat the step before this one
    banked = False                 # there's a result already, so pausing goes back over what came after and not all of it

    def __init__(self, cal):
        self.cal = cal
        self.phase = "intro"
        self.done = False
        self.result = None
        self.hud = Hud()
        self.outbox = []

    def say(self, text):
        self.outbox.append(text)

    def take_speech(self):
        out, self.outbox = self.outbox, []
        return out

    def update(self, frame, speaking):
        raise NotImplementedError

    def on_key(self, key, t):
        """Helper keys that only mean something to one exercise."""


LEVELS = ["low", "medium", "high"]


class Evidence:
    """How well a test was seen, turned into a method and a confidence level."""

    def __init__(self):
        self.frames = self.joints = self.legs = 0
        self.blocked = False       # the helper kept getting in the way, and it went on regardless

    def add(self, joints, legs):
        self.frames += 1
        self.joints += bool(joints)
        self.legs += bool(legs)

    def share(self, what):
        return getattr(self, what) / self.frames if self.frames else 0.0

    @property
    def full_body(self):
        return self.share("legs") >= C.LEGS_SHARE

    def judge(self, start, steady_helps):
        """`start` is the level from shoulders and hips alone."""
        level, why = LEVELS.index(start), []
        if self.full_body:
            level += 1
            why.append("legs in view")
        else:
            why.append("shoulders and hips only")
        if self.share("joints") < C.SHAKY_SHARE:
            level -= 1
            why.append("lost sight of the person at times")
        elif steady_helps and self.share("joints") >= C.STEADY_SHARE:
            level += 1
            why.append("steady tracking")
        if self.blocked:
            level = 0
            why.append("the helper was in the way at times")
        return {"method": "full_body" if self.full_body else "upper_body",
                "confidence": LEVELS[min(max(level, 0), 2)], "why": ", ".join(why)}


class Exercise(Step):
    uses = "front"                 # which calibration it needs: "chair" or "front"
    trust = "medium"               # confidence from shoulders and hips alone
    steady_helps = False           # steady tracking is enough for high confidence
    intro = ""                     # or one version with a helper and one without, see lines.py
    not_ready = ""                 # spoken if the start position isn't reached
    go = L.GO                      # None = run() handles its own starts
    may_leave = False              # walking out of the picture is part of it
    needs_chair = False            # to sit on or to hold: left out when there's no chair
    can_hold = False               # there may be a hand on the chair, if they've said they want to hold on today
    arms_out = False               # it puts the arms out, so an arm near the helper isn't holding on

    def __init__(self, cal):
        super().__init__(cal)
        self.intro = L.pick(self.intro, cal.alone, cal.hold, cal.chair)
        self.cheered = set()
        self.t0 = None             # when "Go" was said
        self.hud.caption = self.intro
        self._ready_since = None
        self._waiting_since = None
        self.evidence = Evidence()
        self.assisted = False      # the helper gave a hand; the session keeps track of it

    def once_more(self):
        """From the top again, without explaining it all again."""
        self.intro = self.hud.caption = L.AGAIN

    def redo(self):
        """Go back over just the part the helper got in the way of. False = there's no such part: start again."""
        return False

    def update(self, frame, speaking):
        if self.phase == "intro":
            self.say(self.intro)
            self.phase = "listen"
        elif self.phase == "listen":
            self._listen(frame, speaking)
        elif self.phase == "ready":
            if not speaking:
                self._start(frame.t)
        elif self.phase == "running":
            legs = self.legs(frame.kp)
            self.evidence.add(self.joints(frame.kp), legs)
            self.hud.legs = legs and self.evidence.full_body
            self.run(frame, speaking)
        elif self.phase == "outro":
            self.done = not speaking

    def _listen(self, frame, speaking):
        if speaking:
            self._ready_since = None
            self._waiting_since = frame.t
            return
        if self._waiting_since is None:
            self._waiting_since = frame.t
        if not self.in_position(frame.kp):
            self._ready_since = None
            self.hud.hint = L.TROUBLE_NOW.get(frame.trouble, self.not_ready)
            if frame.t - self._waiting_since > C.REPROMPT_S:
                self.say(L.TROUBLE.get(frame.trouble, self.not_ready))
                self._waiting_since = frame.t
            return
        if self._ready_since is None:
            self._ready_since = frame.t
        if frame.t - self._ready_since >= C.READY_HOLD_S:
            self.hud.hint = ""
            if self.go:
                self.say(L.READY)
                self.phase = "ready"
            else:
                self._start(frame.t)

    def _start(self, t):
        # The queue is empty here, so "Go" is spoken straight away and the clock matches it
        if self.go:
            self.say(self.go)
        self.t0 = t
        self.phase = "running"

    def cheer(self, line):
        """A few words along the way. Each one only once."""
        if line not in self.cheered:
            self.cheered.add(line)
            self.say(line)

    def judged(self, result):
        """The result, with how it was measured and how far to trust it."""
        out = {**result, **self.evidence.judge(self.trust, self.steady_helps)}
        if self.can_hold and self.cal.hold:
            out["held"] = True     # it's easier with a hand on the chair, so it's only compared with the same
        return out

    def finish(self, result, line):
        self.result = self.judged(result)
        self.say(line)
        if self.assisted:
            self.say(L.ASSISTED)
        self.hud.caption, self.hud.hint = line, ""
        self.hud.progress = self.hud.guide_y = None
        self.hud.clock = ""
        self.hud.legs = False
        self.phase = "outro"

    # ---- what can be seen
    def joints(self, kp):
        """The joints this test can't do without."""
        return P.upper_seen(kp)

    def legs(self, kp):
        """Leg joints that would improve this test. False if none would."""
        return False

    # ---- where the person is
    def seated(self, kp):
        rise = self.cal.rise(kp)
        return rise is not None and rise < C.STAND_DOWN_AT and self.at_chair(kp)

    def at_chair(self, kp):
        h = P.hip(kp)
        return h is None or abs(h[0] - self.cal.chair_x) < C.CHAIR_NEAR * self.cal.torso

    def standing(self, kp):
        h = P.hip(kp)
        return h is not None and h[1] - self.cal.front_stand_y < C.STANDING_TOL * self.cal.front_torso

    def turned(self, kp):
        """1 = facing the camera, 0 = side on, -1 = facing away. None if not seen."""
        width = P.facing(kp)
        return None if width is None else width / self.cal.shoulder_width

    def facing_me(self, kp):
        turned = self.turned(kp)
        return turned is not None and turned >= C.FACING_AGAIN

    def in_position(self, kp):
        raise NotImplementedError

    def run(self, frame, speaking):
        raise NotImplementedError


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"
