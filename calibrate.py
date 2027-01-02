"""Teaches Renou this person's sizes: "Please sit", "Please stand", and in a large space "Face me".

Only shoulders and hips are needed. Leg sizes are stored when the legs happen to be in view."""
from collections import deque
from dataclasses import dataclass, field

import config as C
import lines as L
import pose as P
from exercises.base import Step
from follow import HandUp


@dataclass
class Calibration:
    height_cm: float | None = None     # only to turn reach into centimetres
    alone: bool = False                # nobody there to help
    hears: bool = True                 # Renou's microphone works. Without it, it talks about the buttons instead
    hold: bool = False                 # they'd like to hold on to their chair today
    chair: bool = True                 # there is one; False = testing without, all of it standing
    practice: bool = True              # an everyday session, where anything can be tried again. A check-up measures the first go
    wobbly: bool = False               # last time was, so the chair is recommended
    new: bool = False                  # one of their first times, so a few things are explained
    back: bool = False                 # it's been weeks
    told: str = ""                     # last time something happened that a doctor should hear about first
    taped: bool = False                # test mode, where there may be a recording
    unwell: bool = False               # ...and today
    gentle: bool = False               # what they said while setting up makes the chair a good idea today
    ask_doctor: bool = False           # ...and they should ask a doctor first
    frame: bool = False                # ...and they walk with a frame or a stick
    levels: dict = field(default_factory=dict)             # how far up each exercise has gone, see programme.py
    changes: dict = field(default_factory=dict)            # {exercise: [last time, today]}, where it's different
    fitting: bool = False              # finding a place for Renou, not a session
    sat: bool | None = None            # Renou saw them sit down; None = it couldn't tell
    fit_y: float | None = None         # shoulder height while finding a place for Renou
    tilted: bool = False               # ...and whether it was tilted for this pose, so the one before needs another look
    checks: int = 0                    # how often that happened
    hard: int = 0                      # how often they were asked to stand up, and didn't
    stay_seated: bool = False          # so they're doing what can be done sitting down
    sit_size: tuple | None = None      # torso length and shoulder width while sitting
    sit_again: bool = False            # they turned out not to be sitting, so it's asked again
    # at the chair
    sit_y: float | None = None         # hip height seated
    stand_y: float | None = None       # hip height standing
    sit_shoulder_y: float | None = None
    stand_shoulder_y: float | None = None
    chair_x: float | None = None       # where the hips are when seated
    torso: float | None = None
    # facing the camera
    front_torso: float | None = None
    front_stand_y: float | None = None
    shoulder_width: float | None = None
    # extra
    thigh: float | None = None         # right hip to right knee, facing the camera

    def goal(self, name, held):
        """How many, or for how long, today."""
        steps = C.GOALS[name]
        return steps[min(self.levels.get(name + ":held" * held, 0), len(steps) - 1)]

    def rise(self, kp):
        """0 = seated, 1 = standing. Uses the hips, or the shoulders while the hips are hidden."""
        h = P.hip(kp)
        if h is not None:
            return (self.sit_y - h[1]) / (self.sit_y - self.stand_y)
        s = P.shoulder(kp)
        if s is not None:
            return (self.sit_shoulder_y - s[1]) / (self.sit_shoulder_y - self.stand_shoulder_y)
        return None

    def store_seat(self, kp, hip):
        self.chair_x, self.sit_y = float(hip[0]), float(hip[1])
        self.sit_shoulder_y = float(P.shoulder(kp)[1])
        self.sit_size = P.torso_length(kp), P.facing(kp)

    def store_seated(self):
        """Nobody will stand today, so how they sit is all there is to go by."""
        self.front_torso, self.shoulder_width = self.sit_size
        self.torso = self.front_torso

    def store_front(self, kp):
        self.front_torso = P.torso_length(kp)
        self.front_stand_y = float(P.hip(kp)[1])
        self.shoulder_width = P.facing(kp)
        self.thigh = float(kp[P.R_KNEE, 1] - kp[P.R_HIP, 1]) if P.seen(kp, P.R_HIP, P.R_KNEE) else None


def framing_problem(kp):
    """What to change so shoulders and hips are in the picture, or None."""
    if kp is None or (P.shoulder(kp) is None and P.hip(kp) is None):
        return L.CANT_SEE
    if P.shoulder(kp) is None:
        return L.NO_SHOULDERS
    if P.hip(kp) is None:
        return L.NO_HIPS
    return None


def facing_problem(kp):
    width = P.facing(kp)
    if width is None or width < C.FACING_MIN * P.torso_length(kp):
        return L.TURN_TO_ME
    return None


class _Calibrate(Step):
    """Say the prompt, wait for the right posture held still, store it."""
    prompt = ""
    thanks = ""

    def __init__(self, cal):
        super().__init__(cal)
        self.still = P.Still(C.CAL_STILL_S)
        self.asked_at = self.told_at = None
        self.hud.caption = self.prompt

    def update(self, frame, speaking):
        if self.phase == "intro":
            self.say(self.prompt)
            self.phase, self.asked_at = "running", frame.t
            return
        if self.phase == "outro":
            self.done = not speaking
            return
        if speaking:
            self.asked_at = self.told_at = frame.t
            self.still.reset()
            return
        if self.told_at is None:
            self.told_at = frame.t
        problem = L.TROUBLE.get(frame.trouble) or self.problem(frame.kp)
        self.hud.hint = L.TROUBLE_NOW.get(frame.trouble) or problem or L.STAY
        self.hud.live = {"checks": self.checks(frame.kp, problem), "still": round(self.still.share, 2)}
        if problem or frame.t - self.told_at < C.CAL_SETTLE_S:
            self.still.reset()
        elif self.still.update(frame.t, P.hip(frame.kp), C.CAL_STILL_TOL * P.torso_length(frame.kp)):
            self.store(frame.kp, self.still.median())
            self.say(self.thanks)
            self.hud.hint = L.split(self.thanks)[0]
            self.hud.live = {"checks": [[name, True] for name, _ in self.hud.live["checks"]], "still": 1.0}
            self.phase = "outro"
            return
        if frame.t - self.asked_at > C.REPROMPT_S:
            self.overdue(problem)
            self.asked_at = frame.t

    def overdue(self, problem):
        self.say(problem or self.prompt)

    def checks(self, kp, problem):
        """[[what Renou needs, does it have it]] for the screen."""
        out = [["Shoulders in view", P.shoulder(kp) is not None], ["Hips in view", P.hip(kp) is not None]]
        if self.view == "front":
            out.append(["Facing me", P.upper_seen(kp) and facing_problem(kp) is None])
        return out

    def problem(self, kp):
        issue = framing_problem(kp)
        if issue is None and self.view == "front":
            issue = facing_problem(kp)
        return issue

    def store(self, kp, hip):
        raise NotImplementedError


class Meet(Step):
    """With a helper there are two people in the picture. Whoever lifts a hand is the one to follow, all session."""
    name, title = "meet", "Getting set up"

    def __init__(self, cal):
        super().__init__(cal)
        self.hand = HandUp()
        self.found = None              # the body's number, for the session to lock on to
        self.asked = self.alone_since = None
        self.times = 0                 # asked again this often
        self.hud.caption = L.split(L.MEET)[-1]

    def update(self, frame, speaking):
        bodies = frame.bodies if frame.bodies is not None else [] if frame.kp is None else [frame.kp]
        if self.phase == "intro":
            self.say(L.MEET)
            self.phase, self.asked = "running", frame.t
        elif self.phase == "outro":
            self.done = not speaking
        else:
            self._look(frame.t, bodies, speaking)

    def _look(self, t, bodies, speaking):
        self.found = self.hand.update(t, bodies)
        share = self.hand.share
        # The other way, once it's been offered: the only one in the picture
        if self.found is None and self.times and not speaking and len(bodies) == 1 and not share:
            self.alone_since = t if self.alone_since is None else self.alone_since
            share = min((t - self.alone_since) / C.MEET_ALONE_S, 1.0)
            if share >= 1:
                self.found = 0
        else:
            self.alone_since = None
        self.hud.live = {"still": round(share, 2)}
        self.hud.hint = L.MEET_BOTH if self.hand.both else L.STAY if share else ""
        if self.found is not None:
            self.say(L.MET)
            self.hud.hint, self.phase = L.split(L.MET)[0], "outro"
        elif speaking:
            self.asked = t
        elif t - self.asked > C.REPROMPT_S:
            self.asked = t
            if self.hand.both:
                self.say(L.MEET_BOTH)
            else:
                self.say(f"{L.MEET_AGAIN} {L.MEET_OTHERWISE}")
                self.times += 1


class SitCalibration(_Calibrate):
    """Someone who has sat down is lower than they were a moment ago. If Renou saw that, it says so. If it can see that they
    haven't, it waits for them. If it can't tell (they were sitting all along, or their legs are out of the picture), it
    says neither, and StandCalibration finds out: no rise means they weren't sitting, and it goes back a step."""
    name, title = "sit", "Getting set up"
    thanks = L.SAT

    def __init__(self, cal, view="front"):
        self.prompt = L.SIT_AGAIN if cal.sit_again else L.SIT[view]
        super().__init__(cal)
        self.view = view
        self.talls = deque()           # (time, how tall they looked) in the last seconds
        self.down = None               # how tall they looked once they'd come down. None = they haven't
        self.legs_at = None            # when their legs were last seen standing

    def update(self, frame, speaking):
        if P.upper_seen(frame.kp) and not frame.trouble:
            self._watch(frame.t, frame.kp)
        super().update(frame, speaking)

    def _watch(self, t, kp):
        tall = self._tall(kp)
        self.talls.append((t, tall))
        while t - self.talls[0][0] > C.SIT_WITHIN_S:
            self.talls.popleft()
        if max(v for _, v in self.talls) - tall > C.SIT_DROP:
            self.down = tall if self.down is None else min(self.down, tall)
        elif self.down is not None and tall - self.down > C.SIT_DROP:
            self.down = None           # up again
            self.talls.clear()
        if P.knees_seen(kp) and P.knee(kp)[1] < 1.0 and (P.knee(kp)[1] - P.hip(kp)[1]) / P.torso_length(kp) > C.SIT_THIGH:
            self.legs_at = t
        self.t = t

    @staticmethod
    def _tall(kp):
        """Shoulders above the middle of the picture, in torso-lengths. Walking up to Renou or away from it changes that too if
        Renou is tilted, but never as fast as sitting down."""
        return float((0.5 - P.shoulder(kp)[1]) / P.torso_length(kp))

    def _sitting(self, kp):
        """True, False, or None if there's no telling."""
        if self.down is not None:
            return True
        if self.legs_at is not None and self.t - self.legs_at <= C.SIT_LEGS_S:
            return False
        return None

    def checks(self, kp, problem):
        out = super().checks(kp, problem)
        sitting = self._sitting(kp) if P.upper_seen(kp) else None
        return out if sitting is None else [*out, ["Sitting down", sitting]]

    def problem(self, kp):
        issue = super().problem(kp)
        if issue is None and self._sitting(kp) is False:
            issue = L.SIT_WHEN_READY
        return issue

    def overdue(self, problem):
        super().overdue(L.STILL_STANDING if problem == L.SIT_WHEN_READY else problem)

    def store(self, kp, hip):
        self.cal.sat = self._sitting(kp)
        self.thanks = L.SAT if self.cal.sat else L.SAT_MAYBE
        self.cal.store_seat(kp, hip)


class StandCalibration(_Calibrate):
    name, title = "stand", "Getting set up"
    prompt = L.STAND
    thanks = L.STOOD

    def __init__(self, cal, view="front"):
        self.prompt = L.STAND_NEW if cal.new else L.STAND
        super().__init__(cal)
        self.view = view
        self.lower = P.Still(C.SEAT_HELD_S)

    def update(self, frame, speaking):
        if self.phase == "running" and P.upper_seen(frame.kp) and not frame.trouble and self.cal.sit_y is not None:
            self._check_seat(frame)
        super().update(frame, speaking)

    def _check_seat(self, frame):
        """Much lower than where they were "sitting", and still: only now have they sat down, so this is the seat. Without this,
        someone who was standing all along is asked to stand up for ever."""
        kp, torso = frame.kp, P.torso_length(frame.kp)
        if P.hip(kp)[1] - self.cal.sit_y < C.STAND_MIN_RISE * torso:
            self.lower.reset()
        elif self.lower.update(frame.t, P.hip(kp), C.CAL_STILL_TOL * torso):
            self.cal.store_seat(kp, self.lower.median())
            self.cal.sat, self.cal.hard = True, 0
            self.asked_at = frame.t
            self.lower.reset()

    def _not_up(self, kp):
        return (self.cal.sit_y is not None
                and self.cal.sit_y - P.hip(kp)[1] < C.STAND_MIN_RISE * P.torso_length(kp))

    def checks(self, kp, problem):
        up = P.upper_seen(kp) and not self._not_up(kp)
        return [*super().checks(kp, problem), ["Standing up", up]]

    def problem(self, kp):
        issue = super().problem(kp)
        if issue is None and self._not_up(kp):
            issue = L.UP_WHEN_READY
        self.restart = issue == L.UP_WHEN_READY
        return issue

    def overdue(self, problem):
        if self.restart:
            self.cal.hard += 1.5 if self.cal.sat else 2
        if self.restart and self.cal.hard >= C.HARD_TO_STAND and self.view == "front":
            self.go_back, self.phase = True, "outro"         # the session asks if standing is hard today
        elif self.restart and not self.cal.sat:    # perhaps they were already standing the first time
            self.say(L.NO_RISE)
            self.go_back = self.cal.sit_again = True
            self.phase = "outro"
        else:
            super().overdue(problem)

    def store(self, kp, hip):
        self.cal.stand_y = float(hip[1])
        self.cal.stand_shoulder_y = float(P.shoulder(kp)[1])
        self.cal.torso = P.torso_length(kp)
        if self.view == "front":       # small space: already facing the camera, no need to ask again
            self.cal.store_front(kp)


class FaceCalibration(_Calibrate):
    """Standing, facing Renou. In a large space it comes after the chair tests; without a chair it's all the set-up there is."""
    name, title = "face", "Turn to face me"
    prompt = L.FACE
    thanks = L.FACED

    def __init__(self, cal, view="front"):
        if not cal.chair:
            self.prompt, self.title = L.STAND_FIRST, "Getting set up"
        super().__init__(cal)
        self.view = "front"

    def store(self, kp, hip):
        self.cal.store_front(kp)
