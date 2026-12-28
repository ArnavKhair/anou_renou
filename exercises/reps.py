"""Exercises done a set number of times, with nothing to beat: standing up with a hand on the chair, heel raises, and steps
to the side and back.

Heel raises and steps are both "away from where you were, then back again", so one counter does them all. It learns
where someone rests as they go, because nobody lands on exactly the same spot twice."""
from collections import deque

import numpy as np

import config as C
import lines as L
import pose as P
from .base import Exercise
from .chair_stand import ChairExercise, StandCounter


class ThereAndBack:
    """Counts moves away from a resting place and back. `out`: how far counts. One value in, in torso-lengths."""

    def __init__(self, out, still):
        self.out, self.tol = out, still
        self.home = None
        self.now = 0.0                 # how far from home
        self.way = 0                   # 1 or -1 while they're out
        self.peak = 0.0
        self.counts = {1: 0, -1: 0}
        self.peaks = []
        self.still = P.Still(C.REP_STILL_S)
        self.gone = None               # when they went out
        self.lately = deque(maxlen=5)  # so that one jumpy picture is neither a move nor the end of one

    @property
    def count(self):
        return sum(self.counts.values())

    def restart(self, home):
        """They've gone to stand somewhere else."""
        self.home, self.way, self.now = home, 0, 0.0
        self.lately.clear()
        self.still.reset()

    def update(self, t, value):
        """1 or -1 as they come back from that side, else 0."""
        if value is None:
            return 0
        if self.home is None:
            self.home = value
        self.lately.append(value)
        value = float(np.median(self.lately))
        settled = self.still.update(t, [value], self.tol)
        self.now = value - self.home
        if not self.way:
            if abs(self.now) >= self.out:
                self.way, self.peak, self.gone = (1 if self.now > 0 else -1), abs(self.now), t
            elif settled:
                self._settle()
            return 0
        far = self.now * self.way
        self.peak = max(self.peak, far)
        if far <= min(C.REP_BACK * self.peak, C.REP_BACK_MAX * self.out):      # nearer than where it counts, or it'd count twice
            way, self.way = self.way, 0
            self.counts[way] += 1
            self.peaks.append(self.peak)
            self.still.reset()
            return way
        if settled and t - self.gone > C.REP_STAYED_S:
            self.way = 0               # they've moved, rather than gone out and not come back
            self._settle()
        return 0

    def _settle(self):
        self.home = float(self.still.median()[0])


class Reps(Exercise):
    """So many times, at their own pace. It ends at the goal, or kindly if they've stopped."""
    goal = C.REPS
    now = ""                           # the instruction while it's going on
    waiting = ""                       # said once if nothing has happened yet
    done_line = ""

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.unit = f"of {self.goal}"
        self.last_rep = None

    def reps(self):
        raise NotImplementedError

    def watch(self, frame):
        """Looks at one frame, and updates the count and the dial."""
        raise NotImplementedError

    def result_now(self):
        return {"count": min(self.reps(), self.goal), "goal": self.goal}

    def run(self, frame, speaking):
        before = self.reps()
        self.last_rep = frame.t if self.last_rep is None else self.last_rep
        self.watch(frame)
        n = self.reps()
        if n > before:
            self.last_rep = frame.t
        self.hud.big, self.hud.caption = str(min(n, self.goal)), self.now
        self.hud.progress = min(n / self.goal, 1.0)
        quiet = frame.t - self.last_rep
        if n >= self.goal:
            self.finish(self.result_now(), self.done_line)
        elif quiet > C.REPS_STOPPED_S:
            self.finish(self.result_now(), L.REPS_STOPPED if n else L.MOVE_ON)
        elif quiet > C.REPROMPT_S / 2 and not n:
            self.cheer(self.waiting)
        elif self.goal > 5 and n == self.goal // 2:
            self.cheer(L.REPS_HALFWAY)


class EasyStand(ChairExercise, Reps):
    """Five times up and down, pushing up with the hands. Not timed: it's for practice, not for a score."""
    name, title = "easy_stand", "Easy stands"
    intro, now, waiting, done_line = L.EASY, L.EASY_NOW, L.CHAIR_WAITING, L.EASY_DONE
    goal = C.EASY_STANDS

    def __init__(self, cal):
        super().__init__(cal)
        self.counter = StandCounter()

    def reps(self):
        return self.counter.count - (not self.counter.armed)      # it counts once they're sitting again

    def watch(self, frame):
        self.counter.update(self.cal.rise(frame.kp))
        self.hud.live = {"rise": round(self.counter.rise, 3), "goal": C.STAND_UP_AT, "reached": not self.counter.armed}


class _FromStanding(Reps):
    """Standing, facing Renou, and going one way from there."""
    not_ready = L.STAND_FACING
    can_hold = True
    out = still = 0.0

    def __init__(self, cal):
        super().__init__(cal)
        self.counter = ThereAndBack(self.out, self.still)
        self.before = deque(maxlen=20)             # where they stood just before "Go!"

    def signal(self, kp):
        raise NotImplementedError

    def in_position(self, kp):
        ok = self.standing(kp) and self.facing_me(kp)
        value = self.signal(kp) if ok else None
        if value is None:
            self.before.clear()
        else:
            self.before.append(value)
        return ok

    def reps(self):
        return self.counter.counts[1]              # only up, or only back: bending the knees isn't a heel raise

    def watch(self, frame):
        if self.counter.home is None and self.before:
            self.counter.home = float(np.median(self.before))
        self.counter.update(frame.t, self.signal(frame.kp))
        self.show()

    def show(self):
        """How far they are, on a scale with a notch where it counts."""
        full = 2.5 * self.out
        self.hud.live = {"rise": round(min(max(self.counter.now / full, 0), 1), 3), "goal": round(self.out / full, 3),
                         "reached": bool(self.counter.way)}


class HeelRaise(_FromStanding):
    """Up on the toes and down again. The whole body goes up by a few centimetres, so the shoulders and the hips both
    have to: that leaves out shrugging, leaning and lifted arms. Whether it's the heels that did it can't be seen."""
    name, title = "heel_raise", "Heel raises"
    intro, now, waiting, done_line = L.HEELS, L.HEELS_NOW, L.HEELS_WAITING, L.HEELS_DONE
    out, still = C.HEEL_UP, C.HEEL_STILL

    def signal(self, kp):
        if not P.upper_seen(kp):
            return None
        hips, shoulders = P.hip(kp)[1], P.shoulder(kp)[1]
        if self.phase == "listen":                 # the floor, for each, from wherever they're standing now
            self.floor = hips, shoulders
        return float(min(self.floor[0] - hips, self.floor[1] - shoulders)) / self.cal.front_torso


class SideStep(_FromStanding):
    """Out to the side with the weight on it, and back. Holding on, one side can't step past the chair, so they change over
    halfway. Which way they went is noted, not judged."""
    name, title = "side_step", "Side steps"
    intro, now, waiting, done_line = L.SIDE, None, L.SIDE_WAITING, L.SIDE_DONE
    out, still = C.SIDE_OUT, C.STEP_STILL

    def __init__(self, cal):
        super().__init__(cal)
        self.now = L.pick(L.SIDE_NOW, cal.alone, cal.hold)
        self.swap = None               # changing over: None -> "move" -> "done"

    def reps(self):
        return self.counter.count

    def signal(self, kp):
        return float((P.hip(kp)[0] + P.shoulder(kp)[0]) / 2 / self.cal.front_torso) if P.upper_seen(kp) else None

    def run(self, frame, speaking):
        if self.cal.hold and self.swap != "done" and self.reps() >= self.goal // 2:
            self._change_over(frame, speaking)
            return
        super().run(frame, speaking)

    def _change_over(self, frame, speaking):
        if self.swap is None:
            self.say(L.SIDE_SWAP)
            self.hud.caption, self.hud.live = L.SIDE_SWAP_NOW, {}
            self.swap, self.moved = "move", frame.t
            self.still_there = P.Still(C.READY_HOLD_S)
        if speaking or not self.in_position(frame.kp):
            self.still_there.reset()
            self.moved = frame.t if speaking else self.moved
            if frame.t - self.moved > C.REPS_STOPPED_S:
                self.finish(self.result_now(), L.REPS_STOPPED)
        elif self.still_there.update(frame.t, [self.signal(frame.kp)], self.still) and frame.t - self.moved > C.SIDE_SWAP_S:
            self.counter.restart(float(self.still_there.median()[0]))
            self.last_rep, self.swap = frame.t, "done"
            self.say(L.GO)

    def result_now(self):
        # In the picture someone's right is at the smaller x
        return {**super().result_now(), "right": self.counter.counts[-1], "left": self.counter.counts[1]}

    def show(self):
        self.hud.live = {"shift": round(float(np.clip(self.counter.now / (2 * self.out), -1, 1)), 3), "reached": bool(self.counter.way)}


class BackStep(_FromStanding):
    """A step back with the weight on it, and forward again. All a single camera sees is someone getting a little smaller,
    so the number is an estimate."""
    name, title = "back_step", "Steps back"
    intro, now, waiting, done_line = L.BACK, L.BACK_NOW, L.BACK_WAITING, L.BACK_DONE
    out, still = C.BACK_OUT, C.BACK_STILL
    trust = "low"

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.about = True

    def signal(self, kp):
        """How much further away they look than during set-up: 0.1 = a tenth smaller."""
        return float(np.log(self.cal.front_torso / P.torso_length(kp))) if P.upper_seen(kp) else None
