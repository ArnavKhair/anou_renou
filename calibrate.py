"""Teaches Renou this person's sizes: "Please sit", "Please stand", and in a large space "Face me".

Only shoulders and hips are needed. Leg sizes are stored when the legs happen to be in view."""
from dataclasses import dataclass

import config as C
import lines as L
import pose as P
from exercises.base import Step


@dataclass
class Calibration:
    height_cm: float | None = None     # only to turn reach into centimetres
    alone: bool = False                # nobody there to help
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

    def rise(self, kp):
        """0 = seated, 1 = standing. Uses the hips, or the shoulders while the hips are hidden."""
        h = P.hip(kp)
        if h is not None:
            return (self.sit_y - h[1]) / (self.sit_y - self.stand_y)
        s = P.shoulder(kp)
        if s is not None:
            return (self.sit_shoulder_y - s[1]) / (self.sit_shoulder_y - self.stand_shoulder_y)
        return None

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
        problem = self.problem(frame.kp)
        self.hud.hint = problem or L.STAY
        self.hud.live = {"checks": self.checks(frame.kp, problem), "still": round(self.still.share, 2)}
        if problem or frame.t - self.told_at < C.CAL_SETTLE_S:
            self.still.reset()
        elif self.still.update(frame.t, P.hip(frame.kp), C.CAL_STILL_TOL * P.torso_length(frame.kp)):
            self.store(frame.kp, self.still.median())
            self.say(self.thanks)
            self.hud.hint = self.thanks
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


class SitCalibration(_Calibrate):
    """Sitting can't be recognised from the shoulders and hips alone, so this trusts the person
    and StandCalibration checks it: no rise means they weren't sitting, and it starts again."""
    name, title = "sit", "Getting set up"
    thanks = L.SAT

    def __init__(self, cal, view="front"):
        self.prompt = L.SIT[view]
        super().__init__(cal)
        self.view = view

    def store(self, kp, hip):
        self.cal.chair_x, self.cal.sit_y = float(hip[0]), float(hip[1])
        self.cal.sit_shoulder_y = float(P.shoulder(kp)[1])


class StandCalibration(_Calibrate):
    name, title = "stand", "Getting set up"
    prompt = L.STAND
    thanks = L.STOOD

    def __init__(self, cal, view="front"):
        super().__init__(cal)
        self.view = view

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
        if self.restart:               # perhaps they were already standing the first time
            self.say(L.ONCE_MORE)
            self.go_back = True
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
    name, title = "face", "Turn to face me"
    prompt = L.FACE
    thanks = L.FACED

    def __init__(self, cal, view="front"):
        super().__init__(cal)
        self.view = "front"

    def store(self, kp, hip):
        self.cal.store_front(kp)
