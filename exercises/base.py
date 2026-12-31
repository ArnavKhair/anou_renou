"""Shared shape of every step: intro -> listen -> ready -> running -> (ask -> answered) -> outro -> done.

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
    complete = True                # done in full. Only then is there a tick
    choices = ()                   # while it's asking something: what the big button and Skip answer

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

    @property
    def banked(self):
        """There's a result already, so pausing goes back over what came after and not all of it."""
        return self.result is not None

    def on_key(self, key, t):
        """Keys that only mean something to one step."""


class Coach:
    """One small correction at a time. A fault has to happen twice running before Renou mentions it, each is mentioned at
    most twice, and never two close together. When it's put right, Renou says so, once."""

    def __init__(self, step):
        self.step = step
        self.runs, self.told, self.praised = {}, {}, set()
        self.last = None               # the last one mentioned
        self.at = -1e9
        self.until = -1e9              # show it on the TV until then

    def rep(self, t, faults, speaking):
        """After each one. `faults`: {name: True if it happened this time}."""
        for name, bad in faults.items():
            self.runs[name] = self.runs.get(name, 0) + 1 if bad else 0
        if self.last in faults and not faults[self.last] and self.last not in self.praised and not speaking:
            self.praised.add(self.last)
            self.show(t, L.BETTER)
        elif not speaking and t - self.at >= C.CUE_GAP_S:
            for name in faults:
                if self.runs[name] >= C.CUE_AFTER and self.told.get(name, 0) < C.CUE_TIMES:
                    self.told[name] = self.told.get(name, 0) + 1
                    self.last, self.runs[name] = name, 0
                    line = L.CUES[name]
                    if isinstance(line, list):     # the second time, something else to try, where there's a chair they aren't holding
                        line = line[self.told[name] - 1 if self.step.cal.chair and not self.step.cal.hold else 0]
                    self.show(t, line)
                    break

    def show(self, t, line):
        self.line, self.at, self.until = line, t, t + C.CUE_SHOW_S
        self.step.say(line)

    def caption(self, t, otherwise):
        return self.line if t < self.until else otherwise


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
    upright = False                # done standing, so dropping suddenly isn't part of it (see `Session._watch_over`)
    leans = False                  # ...but the shoulders go down as part of it, so only the hips say anything
    nagged = 0                     # how often they've been asked to get into place, with nothing happening
    keeps_count = False            # after a pause it goes on from the number it had reached
    answer_s = C.TRY_AGAIN_WAIT_S  # no answer for this long after asking twice = no
    go_word = "Go"                 # filling the dial as it begins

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
        self.since = self.asked = None             # when the question began, and when it was last being said
        self.yes = False           # the answer
        self.question = ""
        self.reached = None        # 0..1: how far they'd got when the question came
        self.retried = False       # one more go was offered, and taken
        self.coach = Coach(self)

    def once_more(self):
        """From the top again, without explaining it all again."""
        self.intro = self.hud.caption = L.AGAIN

    def redo(self):
        """Go back over just the part that was interrupted. False = there's no such part: start again."""
        if not self.banked:
            return False
        if self.phase == "ask":
            self.ask(self.question, *self.choices)
        elif self.phase != "outro":
            self.again("")             # part of the way through another go: only that part again
        return True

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
        elif self.phase == "ask":
            self._wait_for_answer(frame.t, speaking)
        elif self.phase == "answered":
            self.answered(self.yes)
        elif self.phase == "outro":
            self.done = not speaking

    # ---- a question at the end: another try, or another minute
    def ask(self, question, yes, no):
        """The big button and Skip answer it. No answer means no."""
        self.say(question)
        self.phase, self.since, self.asked, self.asked_twice = "ask", None, None, False
        self.question, self.choices = question, (yes, no)
        self.reached = self.hud.progress           # and the ring stays there while they decide
        self.hud.caption, self.hud.hint, self.hud.clock = question, "", ""
        self.hud.guide_y, self.hud.legs = None, False

    def on_key(self, key, t):
        if self.phase == "ask" and key in ("space", "skip") and self.since is not None and t - self.since > 0.7:
            self.yes, self.phase = key == "space", "answered"        # not a press that was meant for the exercise

    def _wait_for_answer(self, t, speaking):
        self.since = t if self.since is None else self.since
        if speaking or self.asked is None:
            self.asked = t
        if not self.asked_twice and t - self.asked >= C.ASK_AGAIN_S:
            self.asked_twice, self.asked = True, None
            self.say(L.ASK_AGAIN)
        elif t - self.asked >= self.answer_s:
            self.answered(False)

    def answered(self, yes):
        """To "would you like to try again?"."""
        if yes:
            self.retried = True
            self.again()
        else:
            self.finish(self.short, self.closing, complete=False)

    def again(self, line=L.ANOTHER_GO):
        """Another go: into position, "Ready?", "Go!", without the explanation. What they've done so far still stands."""
        if line:
            self.say(line)
        self.hud.caption, self.hud.big, self.hud.progress, self.hud.live = L.AGAIN_NOW, "", None, {}
        self._ready_since = self._waiting_since = None
        self.cheered.clear()
        self.phase = "listen"

    def fall_short(self, result, line, question, yes, closing):
        """It ended before it was done. Say what was managed, and in practice offer one more go. In a check-up there's no
        second go: the first is the measurement. Either way there's no tick, and nothing that sounds like one."""
        self.complete = False
        self.closing = closing         # said if they'd rather leave it there
        if self.cal.practice and not self.retried:
            self.result = self.judged(result)
            self.short = result
            self.say(line)
            self.ask(question, yes, "Move on")
        else:
            self.finish(result, f"{line} {closing}".strip(), complete=False)

    def _listen(self, frame, speaking):
        if speaking:
            self._ready_since = None
            self._waiting_since = frame.t
            return
        if self._waiting_since is None:
            self._waiting_since = frame.t
        if self.begun(frame):          # copying the coach, or just keen: that counts, so don't make them do it again
            self._start(frame.t, quietly=True)
            return
        if not self.in_position(frame.kp):
            self._ready_since = None
            self.hud.hint = L.TROUBLE_NOW.get(frame.trouble, self.not_ready)
            if frame.t - self._waiting_since > C.REPROMPT_S:
                self.nag(L.TROUBLE.get(frame.trouble, self.not_ready))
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

    def nag(self, line):
        """Asks again. After a few times it says no more: the session asks if they're all right (`Session._watch_over`)."""
        self.nagged += 1
        if self.nagged <= C.NAGGED:
            self.say(line)

    def _start(self, t, quietly=False):
        # The queue is empty here, so "Go" is spoken straight away and the clock matches it
        if self.go and not quietly:
            self.say(self.go)
        self.t0, self.nagged = t, 0
        self.phase = "running"

    def moving_since(self):
        """When they were last told to begin. None = nothing to do yet but listen, or get into place."""
        return self.t0

    def so_far(self):
        """What there is to keep if they stop now. Nothing, unless part of it is worth something by itself."""
        return self.result

    def cheer(self, line):
        """A few words along the way. Each one only once."""
        if line not in self.cheered:
            self.cheered.add(line)
            self.say(line)

    def judged(self, result):
        """The result, with how it was measured and how far to trust it."""
        out = {**result, **self.evidence.judge(self.trust, self.steady_helps)}
        if self.cal.practice and "discuss" in out:
            # One wobble on one day is nothing to see a doctor about, and the check-up is there for that. Not getting up at all is
            out["discuss"] = out.get("count") == 0
        if self.can_hold and self.cal.hold:
            out["held"] = True     # it's easier with a hand on the chair, so it's only compared with the same
        return out

    def finish(self, result, line, complete=True):
        self.complete = complete
        self.result = self.judged(result)
        self.say(line)
        if self.assisted:
            self.say(L.ASSISTED)
        self.hud.caption, self.hud.hint = L.split(line)[0], ""
        # The ring closes for something done in full. Otherwise it stays where they got to
        self.hud.progress = None if complete else self.hud.progress if self.reached is None else self.reached
        self.hud.guide_y = None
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
        if turned is None or turned >= C.FACING_AGAIN:
            return turned is not None
        # Further away, as when sitting down, shoulders look narrower without having turned. So does the rest of the body
        torso = P.torso_length(kp)
        return torso is not None and turned * self.cal.front_torso / torso >= C.FACING_AGAIN

    def begun(self, frame):
        """True if they're already doing it, before "Go!". Only for exercises where that takes nothing away."""
        return False

    def in_position(self, kp):
        raise NotImplementedError

    def run(self, frame, speaking):
        raise NotImplementedError


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"
