"""Renou Level 1. One session: wake -> is someone with you? -> holding on? -> uncover -> (lift a hand) -> calibrate -> exercises, with rests -> results -> cover.

    python app.py --sim                              simulated person, no camera or mic
    python app.py --sim --sim-helper                 ...with a helper who gets in the way once, and helps once
    python app.py --participant P01                  the real thing, small space
    python app.py --participant P01 --checkup        the full set of tests, every few weeks, instead of an everyday session
    python app.py --participant P01 --no-chair       for testing: only what can be done standing, with no chair at all
    python app.py --participant P01 --tv             with a TV plugged in: the TV shows Renou, the Mac shows its buttons
    python app.py --participant P01 --space large    with a 3 m walk, side on
    python app.py --participant P01 --record runs/p01-try1.jsonl
    python app.py --replay runs/p01-try1.jsonl       re-run the logic on a recording

Renou is controlled by its buttons or by voice; nothing on the TV can be clicked. On a Mac, keys stand
in for the buttons: space start/pause/carry on, s skip, m more rest, Esc finish and show results,
b a foot moved (helper, during balance), h assisted on/off, if Renou got that wrong, f TV full screen, q quit
"""
import argparse
import json
import secrets
import time
from pathlib import Path

import numpy as np

import config as C
import exercises
import lines as L
import results as R
from calibrate import Calibration, FaceCalibration, Meet, SitCalibration, StandCalibration
from exercises.base import Step
from follow import Follow, HandUp, touching
from pose import Frame
from screen import commands

SPACE, SKIP, END, WAKE, FOOT, MORE, HELPED = "space", "skip", "end", "wake", "foot", "more", "helped"


# ---- Steps around the exercises -------------------------------------------
class Idle(Step):
    name = "idle"

    def update(self, frame, speaking):
        self.phase = "running"


class Who(Step):
    """Is someone there to help? It has to be answered: it changes what's asked, and how."""
    name, title = "who", "Is someone with you today?"
    ask, again, yes, no = L.WHO, L.WHO_AGAIN, L.WHO_ALONE, L.WHO_HELPER      # yes = the big button

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.caption = L.split(self.ask)[-1]
        self.first = None              # the answer: True = the big button
        self.asked = self.t0 = None
        self.gave_up = False

    def answer(self, first):
        self.cal.alone = first

    def on_key(self, key, t):
        if self.phase == "running" and key in (SPACE, MORE) and t - self.t0 > 0.7:     # not a double press of Start
            self.first = key == SPACE
            self.answer(self.first)
            self.say(L.pick(self.yes, self.cal.alone, chair=self.cal.chair) if self.first else self.no)
            self.phase = "answered"

    def update(self, frame, speaking):
        if self.phase == "answered":
            self.phase = "outro"       # what was just said starts now
        elif self.phase == "outro":
            self.done = not speaking
        elif self.phase == "intro":
            self.say(self.ask)
            self.phase, self.asked, self.t0 = "running", frame.t, frame.t
        elif speaking:
            self.asked = frame.t
        elif frame.t - self.t0 > C.WHO_WAIT_S:
            self.done = self.gave_up = True        # nobody there: go back to the clock
        elif frame.t - self.asked > C.REPROMPT_S:
            self.say(self.again)
            self.asked = frame.t


class Support(Who):
    """Would they like to hold on today? That picks one of the two sessions in config.SESSIONS. It's asked every time,
    because nobody is equally steady every day, and holding on is the big button: the safer choice is the easy one."""
    name, title = "support", "Hold on to your chair today?"
    ask, again, yes, no = L.SUPPORT, L.SUPPORT_AGAIN, L.SUPPORT_YES, L.SUPPORT_NO

    def answer(self, first):
        self.cal.hold = first


class _Shutter(Step):
    """Ask, wait until the camera is covered or uncovered, then move on."""
    want_covered = False
    ask = ""
    thanks = ""

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.caption = self.ask
        self.since = self.asked = None

    def update(self, frame, speaking):
        if self.phase == "outro":
            self.done = not speaking
            return
        if frame.covered == self.want_covered:
            self.since = frame.t if self.since is None else self.since
            if frame.t - self.since >= C.COVER_HOLD_S:
                self.say(self.thanks)
                self.phase = "outro"
                return
        else:
            self.since = None
        if self.asked is None or (not speaking and frame.t - self.asked > C.REPROMPT_S):
            self.say(self.ask)
            self.asked = frame.t


class Uncover(_Shutter):
    name, title = "uncover", "Uncover the camera"
    ask = L.UNCOVER
    thanks = L.UNCOVERED


class Cover(_Shutter):
    name, title, want_covered = "cover", "Cover the camera", True
    ask = L.COVER
    thanks = L.COVERED


class Rest(Step):
    """A breather before the next exercise. Moves on by itself; the button moves on sooner."""
    name, title = "rest", "Rest"

    def __init__(self, cal, upcoming, seconds):
        super().__init__(cal)
        self.upcoming, self.seconds, self.t0 = upcoming, seconds, None
        self.hud.caption = f"Next: {upcoming.title}"

    def on_key(self, key, t):
        if key == MORE:
            self.seconds += C.REST_S

    def update(self, frame, speaking):
        if self.t0 is None:
            self.say(L.NEXT[self.upcoming.name])
            self.phase, self.t0 = "running", frame.t
        left = self.seconds - (frame.t - self.t0)
        self.hud.big = str(max(int(np.ceil(left)), 0))
        self.hud.progress = min(max(1 - left / self.seconds, 0.0), 1.0)
        self.done = left <= 0 and not speaking


class Results(Step):
    name, title = "results", "Results"

    def update(self, frame, speaking):
        if self.phase == "intro":
            self.say(L.RESULTS)
            self.phase, self.t0 = "running", frame.t
        elif frame.t - self.t0 > C.RESULTS_SHOW_S and not speaking:
            self.done = True


# ---- The session ------------------------------------------------------------
class Session:
    """Moves through the steps. Feed it one frame at a time; it returns what to say.
    It knows nothing about cameras, speakers or windows."""

    def __init__(self, names=None, on_results=None, last=None, space=None, height_cm=None, rest_s=None,
                 past=None, helper=None, on_progress=None, meet=True, program="checkup"):
        self.helper = helper           # True or False if that's already known; None = ask
        self.program = program         # "supported", "confident", "checkup" or "no_chair"; None = ask which of the first two
        self.names, self.meet = names, meet
        self.rest_s = C.REST_S if rest_s is None else rest_s
        self.past = past or {}         # earlier headline numbers, for the trend on the results screen
        self.space = space or C.SPACE
        self.height_cm = height_cm
        if program != "checkup" and self.space != "small":
            raise SystemExit("The everyday sessions, and the one without a chair, face Renou all the way through. "
                             "In a large space there's only the check-up.")
        for kind in C.SESSIONS if program is None else [program]:
            self._plan(kind)           # so a mistake in config.py shows now, and not in the middle of a session
        self.on_results = on_results
        self.on_progress = on_progress             # after each exercise, with the results so far
        self.last = last or {}
        self.idle_text = f'Say "{C.WAKE_PHRASE}" or press the button to start.'
        self.idle_foot = ""
        self.hush = False              # set when current speech should be cut off
        self.sessions_done = 0
        self.glanced = 0.0
        self.t = 0.0
        self._reset()

    def _plan(self, program):
        """Every step, from the clock and back to it."""
        names = self.names
        if names is None:
            names = (C.EXERCISES[self.space] if program == "checkup" else C.NO_CHAIR if program == "no_chair"
                     else C.SESSIONS[program])
        unknown = set(names) - set(exercises.ALL)
        if unknown:
            raise SystemExit(f"Unknown exercise in config.py: {', '.join(unknown)}")
        chosen = [exercises.ALL[n] for n in names]
        if program == "no_chair":
            seated = [c.name for c in chosen if c.needs_chair]
            if seated:
                raise SystemExit(f"These need a chair, so they can't be in NO_CHAIR in config.py: {', '.join(seated)}")
            middle = [FaceCalibration, *chosen]    # nobody sits, so how they stand is all there is to learn
        elif self.space == "small":
            if "tug" in names:
                raise SystemExit('Up and Go needs a 3 m walk: use --space large, or "five_stand" in a small space.')
            # Facing the camera throughout, so sitting and standing once covers everything
            middle = [SitCalibration, StandCalibration, *chosen]
        else:
            chair = [c for c in chosen if c.uses == "chair"]
            front = [c for c in chosen if c.uses == "front"]
            middle = [SitCalibration, StandCalibration, *chair] if chair else []
            middle += [FaceCalibration, *front] if front else []
        # On their own there's nobody to mix them up with, so then Meet is passed over
        return [Idle, *([Who] if self.helper is None else []), *([Support] if self.program is None else []), Uncover,
                *([Meet] if self.meet and self.helper is not False else []), *middle, Results, Cover]

    def _reset(self):
        # Until they've said, the plan is for holding on
        self.plan = self._plan(self.program or "supported")
        self.cal = Calibration(height_cm=self.height_cm, alone=self.helper is False, hold=self.program == "supported",
                               chair=self.program != "no_chair")
        self.id = secrets.token_hex(4)             # so that everything saved from one session stays together
        self.results = {}
        self.rows, self.trends = [], []
        self.paused = None             # None, "key", "covered" or "helper"
        self.follow = Follow()
        self.hand = HandUp()           # lifted again when Renou has lost track of who's who
        self.assisted = {}             # {exercise: "seen" or "said"}: who noticed that the helper gave a hand, Renou or someone with the key
        self.corrected = set()         # exercises someone has set by hand: Renou doesn't change those
        self.redos = {}                # {exercise: times done again from the start}
        self.trouble = ""              # why it's paused for the helper
        self._trouble_since = self._clear_since = self._touch_since = self._touch_last = self._told_at = None
        self._covered_since = self._uncovered_since = None
        self._enter(0)

    def _enter(self, i, rest_first=False):
        """Starts step i, or the rest before it."""
        if self.plan[i] is Meet and self.cal.alone:
            i += 1
        self.i = i
        self._trouble_since = self._touch_since = None
        cls = self.plan[i]
        if rest_first:
            self.step, self.entered = Rest(self.cal, cls, self.rest_s), self.t
            return
        at_chair = "front" if self.space == "small" else "side"
        if cls in (SitCalibration, StandCalibration, FaceCalibration):
            self.step = cls(self.cal, at_chair)
        else:
            self.step = cls(self.cal)
            if getattr(cls, "uses", None) == "chair":
                self.step.view = at_chair
            self.step.assisted = cls.name in self.assisted if cls.name in exercises.ALL else False     # helped the first time round still counts
        self.entered = self.t
        if isinstance(self.step, Results):
            self.rows = R.rows(self.results, self.last)
            self.trends = [R.trend(name, r, self.past) for name, r in self.results.items()]
            if self.on_results and any(self.results.values()):
                self.on_results(self.results)
                self.last = R.remember(self.last, self.results)
                for name, r in self.results.items():
                    value = r.get(R.HEADLINE.get(name)) if r else None
                    if value is not None:
                        self.past.setdefault(name, {}).setdefault(R.kind(r), []).append(value)

    def step_age(self, t):
        return t - self.entered

    @property
    def in_exercise(self):
        """Calibration, an exercise or a rest: the parts that can be paused or finished early."""
        return not isinstance(self.step, (Idle, Who, _Shutter, Results))

    @property
    def needs_body(self):
        """Whether to look for the person's body in the picture. Not in a rest: nothing is measured, and it's a lot of
        work. Without the camera picture the body is all there is to see, so then it stays."""
        resting = isinstance(self.step, Rest) and C.FEED_MODE == "video"
        return self.in_exercise and self.paused in (None, "helper") and not resting

    def glance_due(self, t):
        """With a helper, a quick look now and then during a rest, so as not to lose track of who's who."""
        return (isinstance(self.step, Rest) and not self.paused and self.follow.locked and self.follow.people > 1
                and t - self.glanced >= C.GLANCE_S)

    @property
    def can_skip(self):
        """Not during set-up: nothing can be measured without it, so one press would lose the exercises."""
        return self.in_exercise and self.step.name not in ("meet", "sit", "stand", "face")

    def _keep_result(self):
        if self.step.name in exercises.ALL:
            self.results[self.step.name] = self.step.result
            self._note_help(self.step.name)
            if self.on_progress and any(self.results.values()):
                self.on_progress(self.results)

    # ---- the helper
    @property
    def can_correct(self):
        """The exercise whose "assisted" can be put right by hand: this one or, in a rest, the one before."""
        name = self.step.name
        if isinstance(self.step, Rest):
            name = next(reversed(self.results), None)
            name = name if self.results.get(name) else None
        return name if not self.cal.alone and name in exercises.ALL else None

    def _note_help(self, name):
        r = self.results.get(name)
        if r:
            r.pop("assisted", None), r.pop("assisted_by", None)
            if name in self.assisted:
                r.update(assisted=True, assisted_by=[self.assisted[name]])

    def _correct(self, name):
        """Someone with the key says Renou got it wrong: assisted becomes not assisted, and the other way round."""
        self.corrected.add(name)
        if self.assisted.pop(name, None) is None:
            self.assisted[name] = "said"
        if self.step.name == name:
            self.step.assisted = name in self.assisted
        if self.results.get(name):                     # resting: the result is already in
            self._note_help(name)
            if self.on_progress:
                self.on_progress(self.results)

    def _watch_helper(self, frame):
        """During an exercise: pause if the helper is in the way, and notice when they give a hand."""
        step, t = self.step, frame.t
        if step.name not in exercises.ALL or step.phase != "running":
            self._trouble_since = self._touch_since = None
            return
        trouble = "" if frame.trouble == "unsure" and step.may_leave else frame.trouble
        if not trouble:
            self._trouble_since = None
        elif self._trouble_since is None:
            self._trouble_since = t
        elif t - self._trouble_since >= C.BLOCKED_S:
            if self.redos.get(step.name, 0) < C.REDO_MAX:
                self._pause("helper")
                self.trouble, self._clear_since, self._told_at = trouble, None, t
                self.say.append(L.TROUBLE[trouble])
                return
            step.evidence.blocked = True               # enough is enough: carry on, but don't trust it much
        both = frame.kp is not None and frame.other is not None
        touch = touching(frame.kp, frame.other, not step.arms_out) if both else None
        if touch:
            where, plain = touch
            self._touch_since = t if self._touch_since is None else self._touch_since
            self._touch_last = t
            if t - self._touch_since >= (C.TOUCH_S if plain else C.TOUCH_HIDDEN_S):
                frame.touch = tuple(where)
                if step.name not in self.corrected:
                    self.assisted.setdefault(step.name, "seen")
                    step.assisted = True               # noted, not interrupted: doing it again doesn't undo it
        elif self._touch_since is not None and t - self._touch_last > 0.2:
            self._touch_since = None

    def _wait_for_clear(self, frame, speaking):
        """Paused because of the helper: go again once the person is in clear view."""
        t = frame.t
        if frame.trouble and frame.trouble != self.trouble:
            self.trouble, self._told_at = frame.trouble, t - C.REPROMPT_S     # something else is needed now, so say so
        if frame.kp is None or frame.trouble or speaking:
            self._clear_since = None
        elif self._clear_since is None:
            self._clear_since = t
        elif t - self._clear_since >= C.CLEAR_S:
            self.paused = None
            if self.step.redo():
                self.say.append(L.AGAIN)
            else:
                name = self.step.name
                self.redos[name] = self.redos.get(name, 0) + 1
                self._enter(self.i)
                self.step.once_more()
            return
        if speaking:
            self._told_at = max(self._told_at, t)
        elif frame.trouble and t - self._told_at >= C.REPROMPT_S:
            self.say.append(L.TROUBLE[self.trouble])
            self._told_at = t

    def _who_is_who(self, frame):
        """Follows the person. If they get lost, lifting a hand again always works."""
        self.follow(frame)
        if isinstance(self.step, Rest) and C.FEED_MODE == "video" and frame.image is not None:
            self.glanced = frame.t if frame.bodies is not None else self.glanced
            frame.kp = frame.other = None          # only a glance: no skeletons in a rest
        if self.follow.locked and frame.kp is None and frame.bodies and frame.trouble:
            found = self.hand.update(frame.t, frame.bodies)
            if found is not None:
                self.follow.lock(frame, found)
                self.hand.reset()
        else:
            self.hand.reset()

    def _next(self, rest=True):
        if isinstance(self.step, Rest):
            self._enter(self.i)
            return
        if self.step.go_back:
            self._enter(self.i - 1)
            return
        if getattr(self.step, "gave_up", False):
            self._reset()
            return
        if isinstance(self.step, Support):
            self.plan = self._plan("supported" if self.cal.hold else "confident")
        self._keep_result()
        if self.i + 1 == len(self.plan):
            self.sessions_done += 1
            self._reset()
            return
        tired = rest and self.rest_s > 0 and self.step.name in exercises.ALL
        self._enter(self.i + 1, rest_first=tired and self.plan[self.i + 1] is not Results)

    def _end_early(self):
        self._keep_result()
        self.paused = None
        self.hush = True
        self._enter(next(i for i, s in enumerate(self.plan) if s is Results))

    def _pause(self, why):
        self.paused = why
        self.hush = True

    def _resume(self):
        self.paused = None
        self._uncovered_since = None
        if self.step.banked:
            self.step.redo()
            return
        # From the top: half an exercise can't be timed
        self._enter(self.i, rest_first=isinstance(self.step, Rest))

    def _key(self, key, frame):
        if isinstance(self.step, Idle):
            if key in (SPACE, WAKE):
                self._enter(1)
        elif isinstance(self.step, Results):
            if key in (SPACE, SKIP, END):
                self.hush = True
                self._next()
        elif isinstance(self.step, (Who, Uncover)):
            if key == END:
                self.hush = True
                self._reset()
        elif self.in_exercise:
            if key == END:
                self._end_early()
            elif self.step.phase == "ask" and not self.paused:
                return                     # an answer to the question, for the step itself
            elif key == SKIP and self.can_skip:
                self.paused = None
                self.hush = True
                self._next(rest=False)     # skipping isn't tiring
            elif key == SPACE:
                if isinstance(self.step, Rest) and not self.paused:
                    self.hush = True
                    self._next()
                elif not self.paused:
                    self._pause("key")
                elif not frame.covered:
                    self._resume()

    def _watch_shutter(self, frame):
        if frame.covered:
            self._uncovered_since = None
            if self._covered_since is None:
                self._covered_since = frame.t
            if self.paused in (None, "helper") and frame.t - self._covered_since >= C.COVER_HOLD_S:
                self._pause("covered")
        else:
            self._covered_since = None
            if self._uncovered_since is None:
                self._uncovered_since = frame.t
            if self.paused == "covered" and frame.t - self._uncovered_since >= C.COVER_HOLD_S:
                self._resume()

    def update(self, frame, speaking=False, keys=()):
        """One frame in, lines to speak out. `hush` is True if old speech should stop first."""
        self.t = frame.t
        self.hush = False
        self.say = []                  # what the session itself has to say, before the step
        self._who_is_who(frame)
        for key in keys:
            if key == HELPED:
                if self.can_correct:
                    self._correct(self.can_correct)
                continue
            self._key(key, frame)
            if not self.paused:
                self.step.on_key(key, frame.t)
                self.hush |= self.step.phase == "answered"         # no need to hear the rest of the question
        if self.in_exercise:
            self._watch_shutter(frame)
        else:
            self._covered_since = self._uncovered_since = None
        # After a hush the old speech is gone, whatever the flag read at the start of this frame
        speaking = speaking and not self.hush
        if not self.paused:
            self._watch_helper(frame)
        elif self.paused == "helper":
            self._wait_for_clear(frame, speaking)
        if self.paused:
            return self.say
        self.step.update(frame, speaking)
        said = [*self.say, *self.step.take_speech()]
        if isinstance(self.step, Meet) and self.step.found is not None and not self.follow.locked and frame.bodies:
            self.follow.lock(frame, self.step.found)
        if self.step.done:
            self._next()
        return said


def speak(voice, session, lines):
    if session.hush:
        voice.hush()
    for line in lines:
        voice.say(line)


# ---- Recording: keypoints, light level, talking and keys, and with a helper the average colour of what each wears.
# No images. It's written before anyone has worked out who's who, so a replay tests that too.
class Recorder:
    def __init__(self, path, space=None, height_cm=None, rest_s=None, helper=None, program="checkup"):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = path.open("w")
        self.f.write(json.dumps({"space": space or C.SPACE, "height_cm": height_cm, "meet": True,
                                 "rest_s": C.REST_S if rest_s is None else rest_s, "helper": helper,
                                 "program": program}) + "\n")

    def write(self, frame, speaking, keys):
        everyone = {} if frame.bodies is None else {"bodies": [kp.tolist() for kp in frame.bodies], "looks": frame.looks}
        self.f.write(json.dumps({
            "t": frame.t, "kp": None if frame.kp is None else frame.kp.tolist(), **everyone,
            "b": frame.brightness, "c": frame.contrast, "a": round(frame.aspect, 4),
            "talk": speaking, "keys": list(keys)}) + "\n")

    def close(self):
        self.f.close()


def recorded_settings(path):
    """Session settings. Recordings from before small spaces have no settings line, and ones
    from before rests have no "rest_s". Before Renou asked, there was always a helper, and nobody lifted a hand."""
    with open(path) as f:
        first = json.loads(f.readline() or "{}")
    return {"rest_s": 0, "helper": True, "meet": False, **(first if "space" in first else {"space": "large", "height_cm": None})}


def recorded(path):
    """Yields (frame, speaking, keys)."""
    with open(path) as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:         # last line cut short by a crash
                return
            if "space" in d:           # the settings line
                continue
            kp = None if d["kp"] is None else np.array(d["kp"])
            bodies = [np.array(b) for b in d["bodies"]] if "bodies" in d else None
            yield (Frame(t=d["t"], kp=kp, brightness=d["b"], contrast=d["c"], aspect=d["a"], bodies=bodies,
                         looks=d.get("looks")), d["talk"], d["keys"])


def replay(path, names=None):
    """Runs the current logic and thresholds over a recording. Returns [results per session]."""
    out = []
    session = Session(names, on_results=out.append, **recorded_settings(path))
    for frame, speaking, keys in recorded(path):
        session.update(frame, speaking, keys)
    return out


def run_sim(person, names=None, recorder=None, max_s=1500, space=None, height_cm=None, helper=True, program="checkup"):
    """A whole simulated session, as fast as the computer allows. Returns (session, voice, results)."""
    from sim import SimVoice
    voice, out = SimVoice(), []
    session = Session(names, on_results=out.append, space=space, height_cm=height_cm, helper=helper, program=program)
    keys = [SPACE]
    while session.sessions_done == 0:
        frame = person.read(session)
        voice.now = frame.t
        speaking = voice.speaking
        if recorder:
            recorder.write(frame, speaking, keys)
        speak(voice, session, session.update(frame, speaking, keys))
        keys = []
        if frame.t > max_s:
            raise RuntimeError(f"Session stuck in '{session.step.name}' ({session.step.phase})")
    return session, voice, out[0] if out else {}


def print_results(results, last=None):
    for (label, value, note, discuss), r in zip(R.rows(results, last), results.values()):
        print(f"  {label:<20} {value:<16} {note}{'   (worth discussing)' if discuss else ''}")
        if r:
            print(f"  {'':<20} confidence {r['confidence']}: {r['why']}")


# ---- The screen -----------------------------------------------------------------
class PlainWindow:
    """The original OpenCV window (`--plain`), for when there's no browser."""
    TITLE = "Renou"
    KEYS = {ord(" "): SPACE, ord("s"): SKIP, ord("b"): FOOT, ord("h"): HELPED, ord("m"): MORE, 27: END, ord("q"): "quit"}

    def __init__(self):
        import cv2
        import overlay
        self.cv2, self.overlay, self.full, self.closed = cv2, overlay, False, False
        cv2.namedWindow(self.TITLE, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.TITLE, overlay.W, overlay.H)

    def heard(self, label, key):
        pass

    def take_said(self):
        return []

    def show(self, frame, session, voice, sim, listening, wait_s, commanding=False):
        cv2 = self.cv2
        cv2.imshow(self.TITLE, self.overlay.draw_session(frame, session))
        key = cv2.waitKey(max(1, int(1000 * wait_s))) & 0xFF
        if key == ord("f"):
            self.full = not self.full
            cv2.setWindowProperty(self.TITLE, cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_FULLSCREEN if self.full else cv2.WINDOW_NORMAL)
        self.closed = cv2.getWindowProperty(self.TITLE, cv2.WND_PROP_VISIBLE) < 1
        return [self.KEYS[key]] if key in self.KEYS else []

    def close(self):
        self.cv2.destroyAllWindows()


class PageWindow:
    """Renou's proper screens: the pages in `web/`, in windows of their own."""

    def __init__(self, port=0, open_window=True, tv=False):
        from screen import state
        from web import WebScreen
        self.state, self.web = state, WebScreen(port, open_window, tv)
        self.take_said = self.web.take_said
        self.last = (0, "", "")
        print(f"TV and buttons: {self.web.url}room.html\nTV only:        {self.web.url}")

    @property
    def closed(self):
        return self.web.closed

    def heard(self, label, key):
        """A command was understood: the TV shows which, so the person knows it worked."""
        self.last = (self.last[0] + 1, key, label)

    def show(self, frame, session, voice, sim, listening, wait_s, commanding=False):
        # The camera picture only leaves this function during a session, when the TV says the camera is on
        watching = C.FEED_MODE == "video" and session.in_exercise and session.paused != "covered" and not frame.covered
        self.web.show(self.state(frame, session, voice, sim, listening, commanding, self.last),
                      frame.image if watching else None)
        if wait_s > 0:
            time.sleep(wait_s)
        keys = self.web.take_keys()
        if keys:
            self.last = (self.last[0] + 1, keys[-1], "")
        return keys

    def close(self):
        self.web.close()


def run_window(args):
    program = "no_chair" if args.no_chair else "checkup" if args.checkup or (args.space or C.SPACE) == "large" else None
    wake = ears = recorder = None
    if args.sim:
        from sim import SimPair, SimPerson, SimVoice, clumsy_helper
        print("Simulated person: your camera is off. To see yourself, run:  python app.py")
        source, voice = SimPerson(legs_visible=args.sim_legs), SimVoice()
        if args.sim_helper:
            source = SimPair(clumsy_helper(), legs_visible=args.sim_legs)
        if args.sim_voice:
            from voice import Speaker
            voice = Speaker()
        session = Session(on_results=print_results, space=args.space, height_cm=args.height_cm,
                          helper=True if args.sim_helper else None, program=program)
        session.idle_text = "Press the button to start."
        session.idle_foot = "Simulation: press space to start"
    else:
        from chair_check import chair_in_view
        from pose_source import CameraSource
        from voice import Commands, Speaker, WakeWord, open_ears
        source, voice = CameraSource(args.camera), Speaker()
        if not args.no_mic:
            wake, ears = open_ears(WakeWord), open_ears(Commands)

        def save(results):
            try:
                R.save(args.participant, results, session=session.id)
            except (OSError, ValueError) as e:     # not worth stopping someone's session for
                print(f"Couldn't save the results ({e}).")

        def finished(results):
            print_results(results, session.last)

        session = Session(on_results=finished, on_progress=save, last=R.last_results(args.participant), space=args.space,
                          height_cm=args.height_cm, past=R.past_values(args.participant), program=program)
        if wake is None:
            session.idle_text = "Press the button to start."
        if args.record:
            recorder = Recorder(args.record, args.space, args.height_cm, program=program)

    screen = None
    pending = []
    try:
        screen = PlainWindow() if args.plain else PageWindow(args.port, not args.no_open, args.tv)
        begun = time.monotonic()
        while not screen.closed:
            idle = session.step.name == "idle"
            if not args.sim:
                # The rest of the time the picture is only shown, or used to check the shutter
                source.pose_on = session.needs_body or session.glance_due(time.monotonic() - source.start)
                source.people = 1 if session.cal.alone else 2
            available = commands(session, voice.speaking)
            try:                       # the mic is only open while there's something to listen for
                if wake:
                    wake.start() if idle and not voice.speaking else wake.stop()
                if ears:
                    ears.start() if available and not idle else ears.stop()
            except Exception as e:
                print(f"Microphone isn't available ({e}). Use the buttons.")
                wake = ears = None
                session.idle_text = "Press the button to start."
            frame = source.read(session) if args.sim else source.read()
            if frame is None:
                print("The camera stopped sending pictures.")
                break
            if args.sim:
                voice.now = frame.t
            said = screen.take_said()
            if wake and idle and wake.take():
                said.append(C.WAKE_PHRASE.lower())
            if ears:
                said += [p for p in ears.take() if not voice.echoes(p)]
            for phrase in said:
                if phrase in available:
                    label, key = available[phrase]
                    pending.append(key)
                    screen.heard(label, key)
                    break              # one at a time: the next moment may offer different things
            keys, pending = pending, []
            speaking = voice.speaking
            if recorder:
                recorder.write(frame, speaking, keys)
            step = session.step
            speak(voice, session, session.update(frame, speaking, keys))
            if not args.sim and session.step is not step:      # nothing is being measured yet
                measuring_soon = session.in_exercise and not isinstance(session.step, Rest)
                source.refresh(after=C.TRACKER_TIDY if measuring_soon else 0)
            if not args.sim and session.cal.chair and step.name == "uncover" and session.step.name != "uncover":
                if chair_in_view(frame.image) is False:
                    voice.say("I can't see a chair. Please check that it's in the picture.")
            wait = max(0.0, frame.t / args.speed - (time.monotonic() - begun)) if args.sim else 0.0
            # In the simulation, commands can be clicked instead of said
            pending = screen.show(frame, session, voice, args.sim, args.sim or wake is not None, wait,
                                  commanding=args.sim or ears is not None)
            if "quit" in pending:
                break
    except KeyboardInterrupt:
        pass
    finally:
        voice.hush()
        for listener in (wake, ears):
            if listener:
                listener.stop()
        if recorder:
            recorder.close()
        source.close()
        if screen:
            screen.close()


def main():
    ap = argparse.ArgumentParser(description="Renou Level 1")
    ap.add_argument("--participant", default="guest", help="an ID such as P01, never a name")
    ap.add_argument("--space", choices=list(C.EXERCISES), default=C.SPACE,
                    help="small: facing Renou, no walking. large: side on, with a 3 m walk")
    ap.add_argument("--checkup", action="store_true",
                    help="the full set of tests, for every few weeks, instead of an everyday session")
    ap.add_argument("--no-chair", action="store_true",
                    help="for testing: only the exercises done standing, with no chair in the room")
    ap.add_argument("--height-cm", type=float, metavar="CM", help="the person's height, to show reach in cm")
    ap.add_argument("--camera", type=int, help="camera number from `pose_source.py --list`")
    ap.add_argument("--no-mic", "--no-wake", action="store_true", help="keep the mic off; buttons only")
    ap.add_argument("--tv", action="store_true",
                    help="a TV is plugged in: show Renou full screen on it and the buttons on this Mac")
    ap.add_argument("--record", metavar="FILE", help="save keypoints (no images) for --replay")
    ap.add_argument("--replay", metavar="FILE", help="re-run the logic on a recording and print the results")
    ap.add_argument("--sim", action="store_true", help="simulated person, no camera or mic")
    ap.add_argument("--sim-legs", action="store_true", help="with --sim: legs in view too")
    ap.add_argument("--sim-helper", action="store_true", help="with --sim: a helper too, who gets in the way once and helps once")
    ap.add_argument("--speed", type=float, default=1.0, help="with --sim: 4 = four times faster")
    ap.add_argument("--sim-voice", action="store_true", help="with --sim: speak out loud (normal speed only)")
    ap.add_argument("--plain", action="store_true", help="the old, simpler window instead of the browser page")
    ap.add_argument("--port", type=int, default=0, help="fixed port for the page (default: any free one)")
    ap.add_argument("--no-open", action="store_true", help="don't open a window; print the addresses")
    args = ap.parse_args()
    if args.sim_helper and not args.sim:
        ap.error("--sim-helper needs --sim")
    if args.sim_voice and (not args.sim or args.speed != 1):
        ap.error("--sim-voice needs --sim at normal speed")
    if args.no_chair and (args.checkup or args.space == "large"):
        ap.error("--no-chair is a session of its own, for the small space: leave out --checkup and --space large")
    if args.height_cm is not None and not 100 <= args.height_cm <= 230:
        ap.error("--height-cm should be in centimetres, for example 165")
    if args.replay:
        found = replay(args.replay)
        for n, results in enumerate(found, 1):
            print(f"Session {n}")
            print_results(results)
        if not found:
            print("No finished session in this recording.")
        return
    run_window(args)


if __name__ == "__main__":
    main()
