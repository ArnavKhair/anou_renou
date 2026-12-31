"""A simulated person who follows the session's prompts, for `--sim` and the tests.

They know their own truth (`truth`), worked out from how they were told to move and not
from what the exercises counted, so the two can be compared."""
import math

import numpy as np

import config as C
import pose as P
from pose import Frame

FPS = 30
FLOOR = 0.82
LEG = 0.30                          # hip to ankle, picture heights
SHANK = THIGH = LEG / 2
TORSO = 0.20
CHAIR_X = 0.45
LINE = LEG / 0.9 * 3.0              # 3 m, if a leg is 0.9 m


class SimVoice:
    """Silent voice that takes as long as real speech, on the simulated clock."""

    def __init__(self):
        self.now = self.until = 0.0
        self.said = []

    @property
    def speaking(self):
        return self.now < self.until

    @property
    def line(self):
        """(what's being said, seconds into it)"""
        return (self.said[-1][1], self.now - self.said[-1][0]) if self.speaking and self.said else ("", 0.0)

    def say(self, text):
        self.said.append((self.now, text))
        self.until = max(self.until, self.now) + 0.3 + len(text) / C.SIM_VOICE_RATE

    def hush(self):
        self.until = self.now


class SimPerson:
    def __init__(self, stand_period=2.5, tug_seconds=10.4, step_rate=0.8, knee_lift=0.7,
                 count_slowdown=0.8, balance_break=None, cover_at=None, noise=0.0012, seed=1,
                 legs_visible=True, arms=(165, 150), turn_seconds=(4.0, 5.0), back_mistaken=False,
                 turn_early=None, turn_short=0.0, turn_half=False, look_round=False, rep_period=2.5, heel=0.12, side=0.5, back=0.09, gives_up_after=None,
                 reach=0.55, step_on_first_reach=False, stands_when_asked_to_sit=False, steadies=False, scare=None, cant_stand=False,
                 sideways=0.0, picture=(0.0, 1.0)):
        self.legs_visible = legs_visible        # False = the picture stops below the hips
        self.arms = arms                        # highest left, right arm angle
        self.turn_seconds = turn_seconds        # full circle to the right, left
        self.back_mistaken = back_mistaken      # pose model labels a back as a front
        self.turn_early = turn_early            # sets off this long after being told which way, without waiting for "Go!"
        self.turn_short = turn_short            # stops this many degrees before facing Renou squarely
        self.turn_half = turn_half              # goes half way round, then back
        self.look_round = look_round            # turns side on and back while being told
        self.rep_period = rep_period            # seconds for one heel raise or step
        self.heel, self.side, self.back = heel, side, back      # how far: torso-lengths, and for steps back how much smaller they look
        self.gives_up_after = gives_up_after    # stops for good after this many of them
        self.up = self.across = self.smaller = 0.0
        self.beside = 0.0                       # which side of the chair they're standing on, picture heights
        self.rep_part = self.rep_t0 = None
        self.told = {}                          # {turn: when they were told which way}
        self.reach = reach                      # torso-lengths
        self.step_on_first_reach = step_on_first_reach
        self.misheard = stands_when_asked_to_sit
        self.steadies = steadies                # the second go at a balance stance is held
        self.scare = scare                      # (step, seconds after it starts running, "stumble", "fall", "gone", or "sits" down for a rest)
        self.cant_stand = cant_stand            # not today
        self.scared = None                      # when that happened
        self.sideways = sideways                # leans this many degrees with each side step
        self.picture = picture                  # while finding a place: (off to one side, size), until they've been told
        self.placed = False
        self.arm = (0.0, 0.0)
        self.yaw = 0.0
        self.trunk = 0.0                        # the whole body off to one side
        self.tip = 0.0                          # only the shoulders: leaning
        self.stand_period = stand_period        # seconds per chair stand
        self.tug_seconds = tug_seconds          # "Go" to seated
        self.step_rate = step_rate              # right steps per second
        self.knee_lift = knee_lift              # 1 = knee level with hip
        self.count_slowdown = count_slowdown    # pace while counting back
        self.balance_break = balance_break      # (stage 0-3, seconds into the hold)
        self.cover_at = cover_at                # (step name, seconds into it, for how long)
        self.noise = noise
        self.rng = np.random.default_rng(seed)
        self.t = 0.0
        self.rise = 1.0
        self.lift = [0.0, 0.0]                  # left, right knee lift
        self.covered_until = None
        self.truth = {}

    # ---- source interface
    def read(self, session):
        self.t = round(self.t + 1 / FPS, 5)
        covered = self._covered(session)
        kp = None if covered else self._startle(session, self._body(session)).round(5)
        if kp is not None and self.scared and self.scare[2] == "gone":
            kp = None
        light = (4.0, 2.0) if covered else (120.0, 50.0)
        return Frame(t=self.t, kp=kp, brightness=light[0], contrast=light[1])

    def _covered(self, session):
        step = session.step
        if self.covered_until is not None and self.t < self.covered_until:
            return True
        if self.cover_at and step.name == self.cover_at[0] and step.phase == "running" \
                and getattr(step, "t0", None) is not None and self.t - step.t0 >= self.cover_at[1]:
            self.covered_until = self.t + self.cover_at[2]
            self.cover_at = None
            return True
        if step.name == "uncover":
            return session.step_age(self.t) < 1.5           # takes a moment to reach the camera
        if step.name == "cover":
            return session.step_age(self.t) > 2.0
        return step.name in ("idle", "doctor", "where")

    def _startle(self, session, kp):
        """A stumble drops the shoulders by a third of a torso for a moment; after a fall they stay down."""
        step = session.step
        if step.name.startswith("fit_"):
            off, size = (0.0, 1.0) if self.placed else self.picture
            kp[:, :2] = [0.89, 0.5] + (kp[:, :2] - [0.89, 0.5]) * size + [off, 0.0]
            self.placed = self.placed or bool(getattr(step, "told", None))
        if self.scare and not self.scared and step.name == self.scare[0] and step.phase == "running":
            self.running_since = getattr(self, "running_since", None) or self.t
            if self.t - self.running_since >= self.scare[1]:
                self.scared = self.t
        if self.scared:
            since = self.t - self.scared
            if self.scare[2] == "stumble":
                kp[:, 1] += 0.40 * TORSO * max(1 - abs(since - 0.3) / 0.3, 0)
            elif self.scare[2] == "fall":
                kp[:, 1] += 1.6 * TORSO * min(since / 0.5, 1)
            elif self.scare[2] == "sits":
                kp[:, 1] += 0.8 * TORSO * min(since / (self.scare[3] if len(self.scare) > 3 else 3.0), 1)
        return kp

    # ---- what the body does
    def _towards(self, target, speed=1.2):
        target = 0.0 if self.cant_stand else target
        step = speed / FPS
        self.rise += float(np.clip(target - self.rise, -step, step))

    def _body(self, session):
        step = session.step
        running = step.phase == "running" and not session.paused and step.name != "rest"
        # Resting, they get into place for whatever is next
        name = session.plan[session.i].name if step.name == "rest" else step.name
        self.lift, self.arm, self.yaw, self.trunk = [0.0, 0.0], (0.0, 0.0), 0.0, 0.0
        self.up = self.across = self.smaller = self.tip = dx = 0.0
        if name != "side_step":
            self.beside = 0.0
        sitting = session.cal.chair and name in ("sit", "chair_stand", "tug", "arm_raise", "five_stand", "easy_stand", "fit_sit")
        if step.name == "sit" and self.misheard:
            sitting = False
        if step.name == "stand" and step.phase == "outro" and step.go_back:
            self.misheard = False
        if running and step.name in ("chair_stand", "five_stand", "easy_stand"):
            self.rise = self._chair(self.t - step.t0)
        elif running and step.name == "tug":
            self.rise, dx = self._tug(self.t - step.t0)
        else:
            self._towards(0.0 if sitting else 1.0)
        if name == "fit_arms" and running:
            self.arm = (165.0, 165.0)
        if name == "meet" and running:
            self.arm = (160.0, 0.0)
        if name == "reach":
            return self._hide(self._side(1.0, 0.0, self._reach(step) if running else None))
        if session.space == "large" and name in ("idle", "uncover", "sit", "stand", "chair_stand", "tug"):
            return self._hide(self._side(self.rise, dx))
        if running and step.name in ("step_test", "dual_task", "short_march"):
            self._march(step)
        if running and step.name in ("heel_raise", "side_step", "back_step"):
            self._rep(step)
        if running and step.name == "arm_raise":
            tau = self.t - step.t0
            share = min(max((tau - 0.5) / 2, 0), 1) * min(max((6.5 - tau) / 2, 0), 1)
            self.truth["arm_raise"] = self.arms
            self.arm = tuple(a * share for a in self.arms)
        if running and step.name == "turn":
            self.yaw = self._turn(step)
        return self._hide(self._front(*self._feet(step) if step.name == "balance" else (0.0, 0.0)))

    def _hide(self, kp):
        if not self.legs_visible:
            kp[P.L_KNEE:, 2] = 0.0
        return kp

    def _turn(self, step):
        self.truth["turn"] = self.turn_seconds
        n = min(len(step.times), 1)
        way = -1 if n else 1                                # to the right, then to the left
        if step.sub == "wait":
            self.told.setdefault(n, self.t)
        since = self.t - self.told.get(n, self.t)
        if self.look_round and since < 2:
            return way * math.pi / 2 * math.sin(math.pi / 2 * since)
        if self.turn_early is not None:
            since -= self.turn_early
        elif step.go_t is not None and step.sub in ("turning", "lost"):
            since = self.t - step.go_t - 0.5
        else:
            return 0.0
        share = min(max(since / self.turn_seconds[n], 0.0), 1.0)
        if self.turn_half:
            return way * math.pi * (1 - abs(2 * share - 1))
        return way * math.radians(360 - self.turn_short) * share

    def _rep(self, step):
        """Heel raises and steps: out and back, one every `rep_period` seconds."""
        swap = getattr(step, "swap", None)
        if swap == "move":                                  # round the chair, in 2 seconds
            self.beside = min(self.beside + 0.35 / 2 / FPS, 0.35)
        if (step, swap) != self.rep_part:
            self.rep_part, self.rep_t0 = (step, swap), self.t
        tau = self.t - self.rep_t0 - 0.5
        n = int(max(tau, 0) // self.rep_period)
        so_far = n + step.goal // 2 * (swap == "done")
        if tau < 0 or swap == "move" or self.gives_up_after is not None and so_far >= self.gives_up_after:
            return
        share = math.sin(math.pi * tau / self.rep_period) ** 2
        if step.name == "heel_raise":
            self.up = self.heel * TORSO * share
        elif step.name == "back_step":
            self.smaller = self.back * share
        else:
            # Their right is the smaller x. Holding on, always away from the chair; otherwise one side, then the other
            right = swap != "done" if step.cal.hold else n % 2 == 0
            self.across = self.side * TORSO * share * (-1 if right else 1)
            if step.coach.told.get("lean", 0) == 0:         # until they're told
                self.tip = TORSO * math.tan(math.radians(self.sideways)) * share * (-1 if right else 1)

    def _reach(self, step):
        """(hand, shoulder, hip) travel in picture heights, or None for arm down."""
        if step.sub == "tell":
            return None
        if step.sub == "arm":
            return 0.0, 0.0, 0.0
        tau = self.t - step.asked
        share = min(max((tau - 0.5) / 1.5, 0), 1) * min(max((4.5 - tau) / 1.5, 0), 1)
        stepping = self.step_on_first_reach and step.redos == 0
        self.truth["reach"] = self.reach
        return tuple(TORSO * share * x for x in
                     (self.reach, self.reach * 0.7, 0.5 if stepping else -0.1))

    def _chair(self, tau):
        # Halfway up in stand k is at (k + 1/4) periods; it counts if that's before time runs out
        # The fifth stand passes 90% of the way up this far in
        self.truth["five_stand"] = (4 + math.asin(math.sqrt(C.FIVE_END_AT)) / math.pi) * self.stand_period
        self.truth["chair_stand"] = math.ceil(C.CHAIR_S / self.stand_period - 0.25)
        return math.sin(math.pi * tau / self.stand_period) ** 2

    def _tug(self, tau):
        self.truth["tug"] = self.tug_seconds
        up, total = 1.3, self.tug_seconds
        if tau >= total:
            return 0.0, 0.0
        if tau < up:
            return math.sin(math.pi / 2 * tau / up), 0.0
        if tau > total - up:
            return math.sin(math.pi / 2 * (total - tau) / up), 0.0
        half = (total - 2 * up) / 2
        return 1.0, LINE * (1 - abs(tau - up - half) / half)

    def _march(self, step):
        rate, seconds, down = self.step_rate, getattr(step, "seconds", C.STEP_S), C.KNEE_DOWN_AT
        if step.name == "dual_task":
            if step.waiting:
                return
            rate *= self.count_slowdown if step.part else 1
        tau = self.t - step.t0
        self.lift = [self.knee_lift * math.cos(math.pi * rate * tau) ** 2 * min(tau * 2, 1),
                     self.knee_lift * math.sin(math.pi * rate * tau) ** 2]
        # The trunk moves over whichever leg is standing: once each way per right step
        self.trunk = -0.05 * TORSO * math.cos(2 * math.pi * rate * tau) if rate else 0.0
        if step.name in ("step_test", "short_march"):
            self.truth["swings"] = rate * seconds
            # Where in the cycle the knee drops back past halfway-down
            if self.knee_lift >= C.KNEE_UP_AT:
                phase = 1 - math.asin(math.sqrt(down / self.knee_lift)) / math.pi
                self.truth["step_test"] = math.floor(rate * seconds - phase) + 1
            else:
                self.truth["step_test"] = 0

    def _feet(self, step):
        """(sideways foot slip, lifted foot height) for the balance test."""
        lifted = 0.06 if step.stage == 3 and step.phase != "intro" else 0.0
        if self.balance_break and step.sub == "hold" and step.stage == self.balance_break[0] and not (self.steadies and step.tries.get(step.stage)):
            self.truth["balance_break"] = self.balance_break[1]
            if self.t - step.hold_t0 >= self.balance_break[1]:
                if not self.legs_visible:
                    self.trunk = 0.4 * TORSO             # catching themselves moves the whole body
                return (0.0, 0.0) if step.stage == 3 else (0.08, 0.0)
        return 0.0, lifted

    # ---- drawing the joints
    def _finish(self, pts):
        kp = np.zeros((33, 3))
        kp[:, :2] = pts[P.NOSE]
        for i, xy in pts.items():
            kp[i, :2] = xy
        for wrist, knuckle in ((P.L_WRIST, P.L_INDEX), (P.R_WRIST, P.R_INDEX)):
            kp[knuckle, :2] = kp[wrist, :2]
        kp[:, :2] += self.rng.normal(0, self.noise, (33, 2))
        kp[:, 2] = 0.95
        return kp

    def _side(self, rise, dx, reach=None):
        knee = np.array([CHAIR_X + THIGH + dx, FLOOR - SHANK])
        bend = math.asin(min(max(rise, 0.0), 1.0))          # thigh angle: 0 = level, 90 degrees = upright
        hip = knee + THIGH * np.array([-math.cos(bend), -math.sin(bend)])
        shoulder = hip + [0.0, -TORSO]
        ankle = np.array([knee[0], FLOOR])
        hand, elbow = shoulder + [0.08, 0.04], shoulder + [0.03, 0.09]
        if reach is not None:
            hand = shoulder + [0.24 + reach[0], 0.0]
            elbow = shoulder + [0.12 + reach[0], 0.0]
            shoulder = shoulder + [reach[1], 0.0]
            hip = hip + [reach[2], 0.0]
        pts = {P.NOSE: shoulder + [0.03, -0.08]}
        for off, (s, e, w, h, k, a, heel, toe) in (
                (0.0, (P.L_SHOULDER, P.L_ELBOW, P.L_WRIST, P.L_HIP, P.L_KNEE, P.L_ANKLE, P.L_HEEL, P.L_TOE)),
                (0.006, (P.R_SHOULDER, P.R_ELBOW, P.R_WRIST, P.R_HIP, P.R_KNEE, P.R_ANKLE, P.R_HEEL, P.R_TOE))):
            o = np.array([off, 0.0])
            pts.update({s: shoulder + o, e: elbow + o, w: hand + o,
                        h: hip + o, k: knee + o, a: ankle + o, heel: ankle + [-0.01, 0.015] + o,
                        toe: ankle + [0.05, 0.02] + o})
        return self._finish(pts)

    def _front(self, slip, lifted):
        cx = 0.89 + self.trunk
        hip_y = FLOOR - SHANK - THIGH * self.rise         # knees point at the camera when seated
        turn = math.cos(self.yaw)
        if self.back_mistaken:
            turn = abs(turn)
        wide = 0.07 * turn                                # half the shoulder width, as seen
        pts = {P.NOSE: np.array([cx - 0.25 * TORSO * math.sin(self.yaw), hip_y - TORSO - 0.08])}
        # Facing the camera, the person's left is at the larger x
        for side, sign, (s, e, w, h, k, a, heel, toe) in (
                (0, 1, (P.L_SHOULDER, P.L_ELBOW, P.L_WRIST, P.L_HIP, P.L_KNEE, P.L_ANKLE, P.L_HEEL, P.L_TOE)),
                (1, -1, (P.R_SHOULDER, P.R_ELBOW, P.R_WRIST, P.R_HIP, P.R_KNEE, P.R_ANKLE, P.R_HEEL, P.R_TOE))):
            up = self.lift[side] * THIGH + (lifted if side == 1 else 0.0)
            foot = np.array([0.89 + sign * 0.03 + (slip if side == 0 else 0.0), FLOOR - up])
            angle = math.radians(self.arm[side])
            along = np.array([sign * math.sin(angle), math.cos(angle)])
            top = np.array([cx + self.tip + sign * wide, hip_y - TORSO])
            pts.update({s: top, e: top + 0.10 * along, w: top + 0.19 * along,
                        h: np.array([cx + sign * 0.035 * turn, hip_y]),
                        k: np.array([0.89 + sign * 0.033, FLOOR - SHANK - up]),
                        a: foot, heel: foot + [0, 0.012], toe: foot + [sign * 0.012, 0.03]})
        # The whole body higher, further along or smaller. Seen from hip height, so it shrinks towards the hips
        for i, (x, y) in pts.items():
            x, y = 0.89 + (x - 0.89) * math.exp(-self.smaller), hip_y + (y - hip_y) * math.exp(-self.smaller)
            pts[i] = np.array([x + self.across + self.beside, y - self.up])
        return self._finish(pts)

    def close(self):
        pass


def clumsy_helper():
    """What happens in `--sim --sim-helper`: in front of the person during arm raise, a hand on them during balance."""
    return [("arm_raise", "cross", 1.5, 2.0), ("balance", "touch", 6.0, 1.5)]


class SimPair(SimPerson):
    """The person with a helper beside them, as the pose model would give them: two bodies in no particular order,
    and only the helper when they stand in front.

    `events`: (step, what the helper does, seconds after it starts running, for how long). "cross" = stands in front of
    the person, "touch" = puts a hand on their arm, "away" = steps out of the picture. Each happens once."""
    APART = 0.36                                   # picture heights between their middles

    def __init__(self, events=(), alike=False, **kw):
        super().__init__(**kw)
        self.events, self.happening, self.alike = list(events), None, alike
        self.friend = SimPerson(noise=self.noise, seed=7, legs_visible=self.legs_visible)
        self.apart, self.step, self.step_at = self.APART, None, 0.0
        self.blocked = 0                           # pictures in which the person was hidden
        self.last = None

    def _event(self, session):
        step = session.step
        if session.paused:                         # asked to step aside, so they do
            self.happening = None
        if step is not self.step and step.phase == "running":
            self.step, self.step_at = step, self.t
        if self.happening and self.t > self.happening[1]:
            self.happening = None
        for e in [] if self.happening or session.paused else self.events:
            if step is self.step and step.name == e[0] and step.phase == "running" and self.t - self.step_at >= e[2]:
                self.events.remove(e)
                self.happening = e[1], self.t + e[3]
                break
        return self.happening[0] if self.happening else ""

    def read(self, session):
        frame = super().read(session)
        frame.bodies, frame.looks = [], []
        doing = self._event(session)
        goal = 0.0 if doing == "cross" else self.APART
        self.apart += float(np.clip(goal - self.apart, -1.0 / FPS, 1.0 / FPS))
        if frame.kp is None:
            return frame
        me, frame.kp = frame.kp, None
        if self.last is not None and self.last.trouble == "unsure":        # asked who's who: they lift a hand
            me[P.L_WRIST, :2] = P.shoulder(me) + [0.05, -0.12]
        self.last = frame
        x = me[[P.L_SHOULDER, P.R_SHOULDER, P.L_HIP, P.R_HIP], 0].mean()
        # They stand at the person's left, where nobody reaches or walks. That's the larger x, facing the camera
        way = -1 if session.space == "large" and session.step.name in ("sit", "stand", "chair_stand", "tug") else 1
        if session.step.name == "reach":
            way = -1                               # behind their back
        kp = self.friend._hide(self.friend._front(0.0, 0.0))
        kp[:, 0] += x + way * self.apart - 0.89
        if doing == "touch":
            kp[P.R_ELBOW, :2] = kp[P.R_SHOULDER, :2] + [-0.08, 0.06]
            kp[[P.R_WRIST, P.R_INDEX], :2] = me[P.L_ELBOW, :2]
        mine, theirs = [55.0, 45.0, 20.0, 40.0, 40.0, 18.0], [30.0, -20.0, -30.0, 28.0, -18.0, -28.0]
        both = [(me, mine), (kp, mine if self.alike else theirs)]
        if self.apart < 0.1:                       # in front: only the helper can be seen
            both, self.blocked = both[1:], self.blocked + 1
        elif doing == "away":
            both = both[:1]
        for i in self.rng.permutation(len(both)):
            frame.bodies.append(both[i][0].round(5))
            frame.looks.append(both[i][1])
        return frame
