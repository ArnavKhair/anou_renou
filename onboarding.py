"""Finding a place for Renou: only when someone asks for it, with More at the clock or `app.py --setup`. It's done once,
and again only if Renou or the chair moves.

The person stands, lifts their arms and sits, each time inside an outline on the TV. That's everything that has to fit
later, so nobody finds out halfway through a session that their hands leave the picture."""
import config as C
import lines as L
import pose as P
from exercises.base import Step


class Place(Step):
    """Where to put Renou and the chair. They say when it's done."""
    name, title = "where", "A place for Renou"

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.caption = L.PLACE
        self.asked = None

    def on_key(self, key, t):
        if key == "space" and self.phase == "running" and t - self.began > 0.7:
            self.phase, self.done = "answered", True

    def update(self, frame, speaking):
        if self.phase == "intro":
            if self.cal.new:
                self.say(L.WATCHING_TAPED if self.cal.taped else L.WATCHING)
            self.say(L.PLACE)
            self.phase, self.began = "running", frame.t


class _Fit(Step):
    """One pose inside the outline. One thing to change at a time, and only what's needed."""
    title = "A place for Renou"
    pose = ""
    prompt = ""
    hips = C.FIT_STANDING

    def __init__(self, cal):
        super().__init__(cal)
        self.still = P.Still(C.FIT_HOLD_S)
        self.asked_at = self.told = None
        self.hud.caption = self.prompt
        self.hud.live = {"outline": self.pose, "fits": False}

    def update(self, frame, speaking):
        t = frame.t
        if self.phase == "intro":
            self.say(self.prompt)
            self.phase, self.asked_at = "running", t
            self.cal.tilted = False
            return
        if self.phase == "outro":
            self.done = not speaking
            return
        problem = self.problem(frame.kp, frame.aspect)
        self.hud.hint = "" if speaking and self.told is None else problem or L.STAY
        if speaking:
            self.asked_at = t
        if problem:
            self.still.reset()
        elif self.still.update(t, P.hip(frame.kp), 2 * C.CAL_STILL_TOL * P.torso_length(frame.kp)) and not speaking:
            self.fits()
            self.phase = "outro"
        self.hud.live = {"outline": self.pose, "fits": problem is None, "still": round(self.still.share, 2)}
        # What to change is said after a moment, and again after a while
        wait = C.REPROMPT_S / 3 if problem != self.told else C.REPROMPT_S
        if problem and not speaking and t - self.asked_at > wait:
            self.say(problem)
            self.told, self.asked_at = problem, t
            self.cal.tilted |= problem in (L.FIT_UP, L.FIT_DOWN, L.FIT_HIGH, L.FIT_LOW)

    def fits(self):
        self.say(L.FIT_OK)
        self.hud.hint = L.FIT_OK

    def problem(self, kp, aspect):
        if kp is None or (P.shoulder(kp) is None and P.hip(kp) is None):
            return L.CANT_SEE
        if P.shoulder(kp) is None or P.seen(kp, P.NOSE) and kp[P.NOSE, 1] < C.FIT_HEAD:
            return L.FIT_UP
        if P.hip(kp) is None or P.hip(kp)[1] > C.FIT_HIPS:
            return L.FIT_DOWN
        near, far = C.FIT_TORSO[1], C.FIT_TORSO[0]
        torso = P.torso_length(kp)
        if torso > near:
            return L.FIT_BACK
        if torso < far:
            return L.FIT_CLOSER
        if P.hip(kp)[1] < self.hips[0]:
            return L.FIT_HIGH
        if P.hip(kp)[1] > self.hips[1]:
            return L.FIT_LOW
        off = P.hip(kp)[0] - aspect / 2            # facing Renou, the larger x is their left
        if abs(off) > C.FIT_SIDE:
            return L.FIT_RIGHT if off > 0 else L.FIT_LEFT
        return None


class FitStanding(_Fit):
    name, pose, prompt = "fit_stand", "stand", L.FIT_STAND

    def problem(self, kp, aspect):
        issue = super().problem(kp, aspect)
        if issue is None:
            self.cal.fit_y = float(P.shoulder(kp)[1])        # so that sitting can be told from standing
        return issue


class FitArms(_Fit):
    name, pose = "fit_arms", "arms"

    def __init__(self, cal):
        self.prompt = L.FIT_ARMS_AGAIN if cal.checks else L.FIT_ARMS
        super().__init__(cal)

    def problem(self, kp, aspect):
        issue = super().problem(kp, aspect)
        if issue:
            return issue
        up = [a for a in (P.arm_angle(kp, True), P.arm_angle(kp, False)) if a is not None]
        if not up or max(up) < C.FIT_ARMS:
            return L.FIT_LIFT
        # As high as they can go is fine. What matters is that the hands are still in the picture
        for i in (P.L_WRIST, P.R_WRIST):
            x, y = kp[i, :2]
            if not P.seen(kp, i) or not 0.01 < y or not 0.02 < x < aspect - 0.02:
                return L.FIT_HANDS
        return None


class FitSitting(_Fit):
    name, pose, prompt = "fit_sit", "sit", L.FIT_SIT
    hips = C.FIT_SEATED

    def fits(self):
        if self.cal.tilted and self.cal.checks < 2:        # what fitted standing up may not any more
            self.say(L.FIT_TILTED)
            self.go_back, self.cal.checks = True, self.cal.checks + 1
        else:
            self.say(L.FIT_DONE)
        self.hud.hint = L.FIT_OK

    def problem(self, kp, aspect):
        if P.upper_seen(kp) and self.cal.fit_y is not None \
                and P.shoulder(kp)[1] - self.cal.fit_y < C.STAND_MIN_RISE * P.torso_length(kp):
            return L.SIT_WHEN_READY
        return super().problem(kp, aspect)


class TryVoice(Step):
    """Whoever is going to use it says "stop" once. It shows them how, and that Renou can hear them from there."""
    name, title = "fit_voice", "A place for Renou"

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.caption = L.TRY_VOICE
        self.asked, self.times, self.heard = None, 0, False

    def on_key(self, key, t):
        if key == "heard" and self.phase == "running":
            self.heard = True

    def update(self, frame, speaking):
        if not self.cal.hears:
            self.done = True           # the microphone is off, so there's nothing to try
        elif self.phase == "outro":
            self.done = not speaking
        elif self.heard or self.times == 2 and not speaking and frame.t - self.asked > C.REPROMPT_S:
            self.say(L.VOICE_HEARD if self.heard else L.VOICE_NOT_HEARD)
            self.hud.caption = L.split(L.VOICE_HEARD if self.heard else L.VOICE_NOT_HEARD)[0]
            self.phase = "outro"
        elif self.asked is None or not speaking and frame.t - self.asked > C.REPROMPT_S:
            self.say(L.TRY_VOICE if self.asked is None else L.TRY_VOICE_AGAIN)
            self.phase, self.asked, self.times = "running", frame.t, self.times + 1
        elif speaking:
            self.asked = frame.t


STEPS = [Place, FitStanding, FitArms, FitSitting, TryVoice]
