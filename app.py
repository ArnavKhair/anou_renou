"""Renou Level 1. One session: wake -> is someone with you? -> holding on? -> (lift a hand) -> calibrate -> exercises, with rests -> results -> goodbye.
Starting the program is turning Renou on: the camera's cover is open from then until it's closed, and nobody is asked to touch it.

    python app.py --sim                              simulated person, no camera or mic
    python app.py --sim --sim-helper                 ...with a helper who gets in the way once, and helps once
    python app.py --participant P01                  the real thing, small space
    python app.py --participant P01 --checkup        the full set of tests, every few weeks, instead of an everyday session
    python app.py --participant P01 --setup          find a good place for Renou first; also under "Set up" at the clock
    python app.py --participant P01 --no-chair       for testing: only what can be done standing, with no chair at all
    python app.py --participant P01 --tv             with a TV plugged in: the TV shows Renou, the Mac shows its buttons
    python app.py --participant P01 --space large    with a 3 m walk, side on
    python app.py --participant P01 --test           test mode, for the team: records it all as video, in recordings/. Nothing ends up in results/
    python app.py --participant P01 --record runs/p01-try1.jsonl
    python app.py --replay runs/p01-try1.jsonl       re-run the logic on a recording

Renou is used by talking to it. Its buttons are for when that doesn't work, and nothing on the TV can be clicked. On a
Mac, keys stand in for the buttons: space start/pause/carry on, s skip, m more rest, Esc finish and show results,
b a foot moved (helper, during balance), h assisted on/off, if Renou got that wrong, f TV full screen, q quit
"""
import argparse
import json
import secrets
import time
from collections import deque
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

import config as C
import exercises
import lines as L
import onboarding
import pose as P
import results as R
import send
from calibrate import Calibration, FaceCalibration, Meet, SitCalibration, StandCalibration
from exercises.base import Step
from follow import Follow, HandUp, touching
from pose import Frame
from programme import Programme
from screen import buttons, commands, scene
from tape import FOLDER, Tape
from understand import answer

SPACE, SKIP, END, WAKE, FOOT, MORE, HELPED = "space", "skip", "end", "wake", "foot", "more", "helped"
HELP, CHAIR, FREE = "help", "chair", "free"        # "I need help", "With my chair" and "Without it", said halfway through
REPEAT, DIZZY = "repeat", "dizzy"                  # "Say that again" and "I'm dizzy", also only said
CHEST, HURTS, BREATH = "chest", "hurts", "breath"  # "My chest hurts" gets help at once; "it hurts" ends that exercise; "I'm out of breath" gets a rest
STOP, UNCLEAR = "pause", "unclear"                 # "Stop" where the big button isn't Pause; something that wasn't understood
OPTIONS, SETUP = "options", "setup"                # "What can I say?", and "Set up" to the first question
NEXT = "next"                                      # "Start next session": in the prototype's window, not on Renou
BUTTONS = (SPACE, SKIP, MORE, END)


# ---- Steps around the exercises -------------------------------------------
class Idle(Step):
    name = "idle"

    def update(self, frame, speaking):
        self.phase = "running"


class Who(Step):
    """Is someone there to help? The big button is yes in every question. It has to be answered: it changes what's asked, and how."""
    name, title = "who", "Are you on your own today?"
    ask, again, yes, no = L.WHO, L.WHO_AGAIN, L.WHO_ALONE, L.WHO_HELPER      # yes = the big button

    def __init__(self, cal):
        super().__init__(cal)
        if self.name == "who":
            self.ask = L.welcome(cal.back, cal.new, cal.taped)
        self.hud.caption = L.split(self.ask)[-1]
        self.first = None              # the answer: True = the big button
        self.asked = self.t0 = None
        self.times = 0                 # asked again this often
        self.gave_up = False

    def answer(self, first):
        self.cal.alone = first

    def on_key(self, key, t):
        if self.phase == "running" and key in (SPACE, MORE) and t - self.t0 > 0.7:     # not a double press of Start
            self.first = key == SPACE
            self.answer(self.first)
            self.say(L.pick(self.yes, self.cal.alone, chair=self.cal.chair) if self.first else self.no)
            if self.name == "who" and self.first and not self.cal.practice:
                self.say(L.CHECKUP_ALONE)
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
            # First what to say. If that doesn't help either, which button it is
            self.say(f"{self.again} {L.YES_OR_NO_PRESS}" if self.times else self.again)
            self.asked, self.times = frame.t, self.times + 1


class Support(Who):
    """Would they like to hold on today? That picks one of the two sessions in config.SESSIONS. It's asked every time,
    because nobody is equally steady every day, and holding on is the big button: the safer choice is the easy one."""
    name, title = "support", "Hold on to your chair today?"
    ask, again, yes, no = L.SUPPORT, L.SUPPORT_AGAIN, L.SUPPORT_YES, L.SUPPORT_NO

    def __init__(self, cal):
        self.ask = L.SUPPORT_WOBBLY if cal.wobbly else L.SUPPORT_GENTLE if cal.gentle else L.SUPPORT
        super().__init__(cal)

    def answer(self, first):
        self.cal.hold = first


class Doctor(Who):
    """Last time ended with "tell your doctor before we do this again". Renou can't check, but it doesn't forget either."""
    name, title = "doctor", "Have you told your doctor?"
    again, yes, no = L.DOCTOR_AGAIN, L.DOCTOR_YES, L.DOCTOR_NO

    def __init__(self, cal):
        self.ask = L.DOCTOR_ASK[cal.told]
        super().__init__(cal)

    def answer(self, first):
        if self.cal.told == "health":              # so the chair is recommended
            self.cal.gentle = True
        else:
            self.cal.wobbly = True
        self.gave_up = not first       # back to the clock


class Seated(Who):
    """They haven't stood up in set-up, however often they were asked. Then it's not a day for standing."""
    name, title = "seated", "Is standing hard today?"
    ask, again, yes, no = L.SEATED, L.SEATED_AGAIN, L.SEATED_YES, L.SEATED_NO

    def answer(self, first):
        self.cal.stay_seated = first
        self.cal.hard = 0
        if not first:
            self.cal.sat = None        # perhaps they never sat down. Then it goes back a step, instead of asking for ever

    def update(self, frame, speaking):
        """Getting up is an answer too."""
        kp = frame.kp if P.upper_seen(frame.kp) else None
        up = kp is not None and self.cal.sit_y - P.hip(kp)[1] >= C.STAND_MIN_RISE * P.torso_length(kp)
        self.up_since = (getattr(self, "up_since", None) or frame.t) if up else None
        if up and self.phase == "running" and frame.t - self.up_since >= C.CAL_STILL_S:
            self.first = False
            self.answer(False)
            self.done = True
        else:
            super().update(frame, speaking)


class Health(Who):
    """One question about their health, while setting up and never in a session. Yes is the big button here too, and the careful
    answer. What they say isn't kept: only whether to see a doctor first, and whether they'll want their chair."""
    title = "Your health"
    number = 0

    def __init__(self, cal):
        self.ask = f"{L.HEALTH_WHY_TAPED if cal.taped else L.HEALTH_WHY} {L.HEALTH[self.number]}" if not self.number else L.HEALTH[self.number]
        self.again = f"{L.HEALTH[self.number]} {L.HEALTH_AGAIN}"
        super().__init__(cal)

    def on_key(self, key, t):
        if self.phase != "running" or key not in (SPACE, MORE) or t - self.t0 <= 0.7:
            return
        self.first = key == SPACE
        if self.number < len(L.HEALTH) - 1:
            self.cal.ask_doctor |= self.first
        else:
            self.cal.frame = self.first
            for line in [L.HEALTH_FRAME] * self.first + [L.HEALTH_ASK if self.cal.ask_doctor else L.HEALTH_OK]:
                self.say(line)
        self.phase = "answered"


HEALTH = [type(f"Health{i + 1}", (Health,), {"name": f"health{i + 1}", "number": i}) for i in range(len(L.HEALTH))]


class Goodbye(Step):
    """The last words, and back to the clock by itself. There's no cover to close: that's Renou's own job."""
    name, title = "goodbye", "All done"

    def __init__(self, cal):
        super().__init__(cal)
        self.hud.caption = L.GOODBYE_LATER if cal.unwell else L.GOODBYE_SETUP if cal.fitting else L.GOODBYE
        self.t0 = None

    def update(self, frame, speaking):
        if self.phase == "intro":
            self.say(self.hud.caption)
            self.phase, self.t0 = "outro", frame.t
        else:                          # long enough to read it, for someone who can't hear it
            self.done = not speaking and frame.t - self.t0 >= C.GOODBYE_S


def coming_up(cls, cal):
    """What's next, and if there's more or less of it than last time."""
    return L.coming_up(cls.name, cal.changes.get(cls.name + ":held" * (cal.hold and getattr(cls, "can_hold", False))))


class Rest(Step):
    """A breather before the next exercise. Moves on by itself; the button moves on sooner."""
    name, title = "rest", "Rest"

    def __init__(self, cal, upcoming, seconds, also=""):
        super().__init__(cal)
        self.also = also               # something to say first, once
        self.upcoming, self.seconds, self.t0 = upcoming, seconds, None
        self.hud.caption = f"Next: {upcoming.title}"

    def on_key(self, key, t):
        if key == MORE:
            self.seconds += C.MORE_REST_S
            self.say(L.MORE_REST)

    def update(self, frame, speaking):
        if self.t0 is None:
            self.say(f"{self.also} {coming_up(self.upcoming, self.cal)}".strip())
            self.phase, self.t0 = "running", frame.t
        left = self.seconds - (frame.t - self.t0)
        self.hud.big = str(max(int(np.ceil(left)), 0))
        self.hud.progress = min(max(1 - left / self.seconds, 0.0), 1.0)
        self.done = left <= 0 and not speaking


class Results(Step):
    """How it went, one thing to practise and when to do it again. Sending is up to them, from their own phone."""
    name, title = "results", "Results"
    summary = None                     # the session fills these in
    square = None
    sending = False

    def on_key(self, key, t):
        if key == MORE and self.square and self.phase == "running":
            self.sending = not self.sending
            self.t0 = t
            if self.sending:
                self.say(L.SEND)

    def update(self, frame, speaking):
        if self.phase == "intro":
            self.say(R.spoken(self.summary))
            self.phase, self.t0 = "running", frame.t
        elif speaking:
            self.t0 = frame.t
        elif frame.t - self.t0 > (C.SEND_SHOW_S if self.sending else C.RESULTS_SHOW_S):
            self.done = True


# ---- The session ------------------------------------------------------------
class Session:
    """Moves through the steps. Feed it one frame at a time; it returns what to say.
    It knows nothing about cameras, speakers or windows."""

    def __init__(self, names=None, on_results=None, last=None, space=None, height_cm=None, rest_s=None,
                 past=None, helper=None, on_progress=None, meet=True, program="checkup", planned=None, new=False, wobbly=False,
                 count=None, last_day=None, unwell=None, programme=None, levels=None, taped=False, hears=True):
        self.helper = helper           # True or False if that's already known; None = ask
        self.program = program         # "supported", "confident", "checkup" or "no_chair"; None = ask which of the first two
        self.names, self.meet = names, meet
        self.planned = planned         # the day they said they'd do this again
        self._new = new                # one of their first times: it says how to stop, and how to get help
        self.programme = programme     # which session this is, and how much of everything. None = the starting numbers, always
        self._hears = hears
        self.taped = taped             # test mode, so Renou can't say that it keeps no video or sound
        self._levels = levels or {}    # from a recording: how far up each exercise was then
        self.health, self.frame = (programme.health, programme.frame) if programme else ("", False)
        self.count = programme.session - 1 if programme else count             # how many times they've done this before, if that's known
        self.last_day = last_day
        self.unwell = unwell or ("health" if self.health == "ask" else None)           # what happened last time, if a doctor should hear about it first
        self.plus_at = None            # plus was pressed at the clock: once more, and it's the setting up
        self.wobbly = wobbly           # last time didn't go so steadily, so it recommends the chair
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
        self.sessions_done = self.setups_done = 0
        self.pressed = None            # when a button was last pressed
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
        return [Idle, *([Who] if self.helper is None else []), *([Support] if self.program is None else []),
                *([Meet] if self.meet and self.helper is not False else []), *middle, Results, Goodbye]

    def _reset(self):
        # Until they've said, the plan is for holding on
        self.plan = self._plan(self.program or "supported")
        self.cal = Calibration(height_cm=self.height_cm, alone=self.helper is False, hold=self.program == "supported",
                               chair=self.program != "no_chair", practice=self.program != "checkup",
                               wobbly=self.wobbly, gentle=self.frame, frame=self.frame,
                               levels=dict(self.programme.levels if self.programme else self._levels),
                               changes=dict(self.programme.changes) if self.programme else {}, new=self.new, told=self.unwell or "",
                               back=self.away, taped=self.taped, hears=self.hears)
        self.id = secrets.token_hex(4)             # so that everything saved from one session stays together
        self.results = {}
        self.events = []               # what happened that matters more than any number: see `lines.EVENTS`
        self.scares = 0                # stumbles, and things that hurt. After the second it's enough for today
        self.leave = ""                # "stumble" or "pain": this exercise isn't gone back to
        self.avoid = set()             # ...and it isn't homework either
        self.was_down = False          # lower than a chair for a while. Whether that was a fall is asked once they're up
        self.dropped = None            # when they suddenly got lower
        self.breath_at = None          # out of breath: when to ask if it's coming back
        self.letting_go = False        # asked whether to go on without the chair
        self.greeted = False           # told what's good to know the first times
        self.warned = False            # told when to stop, before the first exercise
        self.rows, self.trends = [], []
        self.paused = None             # None, "key", "covered", "helper", or after a scare "check" and "help"
        self.watch = deque()           # how high their shoulders were in the last moments, for noticing a sudden drop
        self.low_since = self.gone_since = self.ended_at = self.floor_since = None
        self.body = None               # what was last seen of them, also in a rest or a pause
        self.check = {}                # "are you all right?": when it was asked, and what the question is now
        self.recheck = None            # when to ask again, if they said yes but weren't up
        self.paused_at = self.reminded = None
        self.finishing = False         # asked whether to finish for today
        self.unclear = [None, 0]       # which question it didn't catch the answer to, and how often
        self.heard = []                # the last thing said, in case they didn't catch it
        self.suggested = False         # the chair was offered for the rest of the session
        self.follow = Follow()
        self.hand = HandUp()           # lifted again when Renou has lost track of who's who
        self.assisted = {}             # {exercise: "seen" or "said"}: who noticed that the helper gave a hand, Renou or someone with the key
        self.corrected = set()         # exercises someone has set by hand: Renou doesn't change those
        self.redos = {}                # {exercise: times done again from the start}
        self.trouble = ""              # why it's paused for the helper
        self._trouble_since = self._clear_since = self._touch_since = self._touch_last = self._told_at = None
        self._covered_since = self._uncovered_since = None
        self._enter(0)

    @property
    def hears(self):
        """Whether the microphone works. Without it, everything Renou says is about the buttons."""
        return self._hears

    @hears.setter
    def hears(self, works):
        self._hears = self.cal.hears = works

    @property
    def away(self):
        """It's been weeks."""
        return self.last_day is not None and (date.today() - self.last_day).days >= C.AWAY_DAYS

    @property
    def can_go_on(self):
        """Whether "Start next session" does something: this one has been done, and it's over."""
        return self.programme is not None and self.programme.did and not self.cal.fitting and isinstance(self.step, (Idle, Results, Goodbye))

    def _next_session(self):
        """Only ever because someone asked for it. It begins straight away."""
        self.programme.next(away=self.away)
        self.last, self.past, self.count = self.programme.last(), self.programme.past(), self.programme.session - 1
        self._begin()

    def _begin(self):
        self.hush = True
        self._reset()                  # it may have been on the clock for weeks
        if self.unwell:
            self.plan.insert(1, Doctor)
        self._enter(1)

    def minutes(self, program):
        """About how long it takes with today's numbers."""
        held = program == "supported"
        more = 0.0
        for name in set(C.SESSIONS[program]) & set(C.GOALS):
            extra = self.cal.goal(name, held and exercises.ALL[name].can_hold) - C.GOALS[name][0]
            more += extra if name == "short_march" else extra * C.REP_TAKES_S
        return C.MINUTES[program] + round(more / 60)

    def begin_setup(self):
        """Finding a place for Renou. Only ever when it's asked for."""
        self._reset()
        self.cal.alone = self.cal.fitting = True             # one person is enough, and only one is looked for
        self.plan = [Idle, *onboarding.STEPS, *HEALTH, Goodbye]
        self._enter(1)

    def _enter(self, i, rest_first=False, also=""):
        """Starts step i, or the rest before it."""
        if self.plan[i] is Meet and self.cal.alone:
            i += 1
        self.unclear = [None, 0]
        self.i = i
        self._trouble_since = self._touch_since = None
        self.leave, self.breath_at, self.letting_go = "", None, False
        self._watch_afresh()
        cls = self.plan[i]
        if rest_first:
            sit = "" if also else L.SIT_FOR_IT if self.cal.chair else L.BREATHER
            self.step, self.entered = Rest(self.cal, cls, self.rest_s, also or sit), self.t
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
            for name, r in self.results.items():
                if R.lower_twice(name, r, self.past) and not self.cal.back:
                    r["discuss"] = True
            if any(self.results.values()):
                if self.programme is None:
                    self.count = None if self.count is None else self.count + 1
                self.last_day = date.today()
            self._sum_up()
            if self.program not in ("checkup", "no_chair") and any(self.results.values()):
                self.planned = datetime.now().date() + timedelta(days=C.NEXT_DAYS)
            if self.over:
                self.planned = None    # not before they've seen a doctor
            self.wobbly = R.unsteady(self.results, self.events)
            self.trends = [R.trend(name, r, self.past) for name, r in self.results.items()]
            if self.on_results and any(self.results.values()):
                self.on_results(self.results)
            if self.on_results and any(self.results.values()) and self.programme is None:      # with one, they count once the next begins
                self.last = R.remember(self.last, self.results)
                for name, r in self.results.items():
                    value = r.get(R.HEADLINE.get(name)) if r else None
                    if value is not None:
                        self.past.setdefault(name, {}).setdefault(R.kind(r), []).append(value)

    def _sum_up(self):
        self.rows = R.rows(self.results, self.last)
        self.step.summary = R.summary(self.results, self.last, sum(c.name in exercises.ALL for c in self.plan),
                                      checkup=self.program == "checkup", events=self.events, avoid=self.avoid,
                                      away=self.cal.back, count=self.programme.session if self.programme else self.count)
        if any(self.results.values()) or self.step.summary["event"]:
            self.step.square = send.square(send.message(self.step.summary, self.rows, events=self.events, day=L.my_day(
                self.program == "checkup", self.cal.hold, self.cal.alone, self.cal.stay_seated)))

    def _note(self, event):
        """Something happened. It's in the results from now on, whatever else they did."""
        if event not in self.events:
            self.events.append(event)
        if event in L.SERIOUS:
            self.unwell, self.cal.unwell = event, True               # also the next time
        if event in ("stumble", "pain") and self.step.name in exercises.ALL:
            self.avoid.add(self.step.name)
        if isinstance(self.step, Results) and self.step.summary:
            self._sum_up()
            self.planned = None if self.over else self.planned
        self._progress()

    @property
    def over(self):
        """Enough for today, however they feel about it."""
        return self.scares >= 2 or any(e in L.SERIOUS for e in self.events)

    @property
    def new(self):
        return self._new if self.count is None else self.count < 3

    def step_age(self, t):
        return t - self.entered

    @property
    def in_exercise(self):
        """Calibration, an exercise or a rest: the parts that can be paused or finished early."""
        return not isinstance(self.step, (Idle, Who, Goodbye, Results, onboarding.Place))

    @property
    def needs_body(self):
        """Whether to look for the person's body in the picture. Not in a rest: nothing is measured, and it's a lot of
        work. Without the camera picture the body is all there is to see, so then it stays."""
        resting = isinstance(self.step, Rest) and C.FEED_MODE == "video"
        return self.in_exercise and self.paused in (None, "helper", "check", "help") and not resting

    def glance_due(self, t):
        """A quick look now and then during a rest or a pause: nobody should be lying on the floor, and with a helper it
        mustn't lose track of who's who."""
        return self._glancing and self.paused != "covered" and t - self.glanced >= C.GLANCE_S

    @property
    def _glancing(self):
        return isinstance(self.step, Rest) and not self.paused or self.paused == "key"

    @property
    def can_skip(self):
        """Not during set-up: nothing can be measured without it, so one press would lose the exercises."""
        return self.in_exercise and self.step.name not in ("meet", "sit", "stand", "face")

    def _progress(self):
        if self.programme:
            self.programme.note(self.id, self.results, self.events, self.avoid, self.cal.hold, practice=self.program != "checkup")
        if self.on_progress:
            self.on_progress(self.results)

    def _keep_result(self):
        if self.step.name in exercises.ALL:
            r = self.results[self.step.name] = self.step.so_far()
            if r and not self.step.complete:
                r["unfinished"] = True
            self._note_help(self.step.name)
            if any(self.results.values()) or self.events:
                self._progress()

    # ---- are they all right?
    def _watch_afresh(self):
        self.watch.clear()
        self.low_since = self.gone_since = self.ended_at = self.floor_since = self.dropped = None

    def _level(self):
        """How high their hips are: 1 = standing, 0 = sitting, well below 0 = on the floor. None = it can't tell."""
        kp = self.body
        if not P.upper_seen(kp) or self.cal.front_stand_y is None and self.cal.stand_y is None:
            return None
        if self.cal.stand_y is not None and (self.space == "small" or getattr(self.step, "uses", "") == "chair"):
            return self.cal.rise(kp)
        if self.cal.front_stand_y is None:
            return None
        return 1 - (P.hip(kp)[1] - self.cal.front_stand_y) / (C.SEAT_BELOW * self.cal.front_torso)

    def _on_the_floor(self, t):
        """Lower than any chair, for a few seconds. Looked for all the time: exercising, resting, listening or paused."""
        if self.body is None:
            return False               # not looked at just now, or out of the picture
        level = self._level()
        if level is None or level > C.ON_THE_FLOOR:
            self.floor_since = None
            return False
        self.floor_since = t if self.floor_since is None else self.floor_since
        return t - self.floor_since >= C.LOW_S

    def _watch_over(self, frame):
        """On the floor, at any time. In something done standing also a sudden drop, or going out of sight. A stumble may end
        the exercise by itself, so it goes on looking for a moment after one that wasn't finished. Sitting down slowly is
        having a rest, and nothing to be alarmed about."""
        step, t = self.step, frame.t
        if frame.trouble or frame.covered:
            self._watch_afresh()
            return
        if self._on_the_floor(t) or getattr(step, "nagged", 0) > C.NAGGED:
            self._ask_if_all_right(t, "down" if self.floor_since is not None and t - self.floor_since >= C.LOW_S else "")
            return
        if self.dropped is not None:
            self._where_did_they_go(t)
            return
        if step.name not in exercises.ALL or step.phase not in ("running", "ask", "answered", "outro"):
            self.watch.clear()
            self.low_since = self.gone_since = self.ended_at = None
            return
        if step.phase != "running":
            self.ended_at = t if self.ended_at is None else self.ended_at
            if step.complete or t - self.ended_at > C.CHECK_AFTER_S:
                return
        else:
            self.ended_at = None
        kp = frame.kp if P.upper_seen(frame.kp) else None
        if kp is None:
            self.gone_since = t if self.gone_since is None else self.gone_since
            if t - self.gone_since >= C.GONE_S and not step.may_leave:
                self._ask_if_all_right(t)
            return
        self.gone_since = None
        if not step.upright:           # sitting down is what it's about
            return
        y = float((P.hip(kp) if step.leans else P.shoulder(kp))[1]) / self.cal.front_torso
        self.watch.append((t, y))
        while t - self.watch[0][0] > C.SUDDEN_S:
            self.watch.popleft()
        # Twice running, so that one bad picture isn't a scare
        if len(self.watch) > 2 and min(self.watch[-1][1], self.watch[-2][1]) - min(v for _, v in self.watch) >= C.SUDDEN_DROP:
            self.dropped = t           # it may only be someone sitting down
            self.levels = []
            return
        level = self._level()
        self.low_since = (t if self.low_since is None else self.low_since) if level is not None and level < C.SEATED else None
        if self.low_since is not None and t - self.low_since >= C.LOW_S and step.phase == "running":
            self._sat_down()

    def _sat_down(self):
        self._pause("key")
        self._watch_afresh()
        self.say.append(L.SAT_DOWN)

    def _where_did_they_go(self, t):
        """A moment after a sudden drop. On their chair, and still: they're having a rest. On the floor, or up again after
        a stumble, or out of sight: ask."""
        level = self._level()
        self.levels.append((t, level))
        if t - self.dropped < C.SETTLE_S:
            return
        late = [v for at, v in self.levels if at > t - C.SETTLE_S / 3]
        if None not in late and max(late) - min(late) < C.SAT_STILL and C.ON_THE_FLOOR < level < C.SEATED:
            self._sat_down()
        else:
            self._ask_if_all_right(t, "down" if level is not None and level <= C.ON_THE_FLOOR else "stumble")

    def _ask_if_all_right(self, t, why="", line=L.ALL_RIGHT, kind="ok"):
        """`why`: what was seen or said. "" is nothing in particular, such as out of the picture, and that isn't an event."""
        if why == "down":              # a fall, or a shoelace? That's asked once they're up
            self.was_down = True
        elif why:
            self._note(why)
        self.scares += why in ("stumble", "pain")
        if why in ("stumble", "pain") and self.step.name in exercises.ALL:
            self.leave = self.leave or why
        self._pause("check")
        self._watch_afresh()
        self.step.nagged = 0
        self.check = {"since": t, "asked": t, "why": why, "kind": kind, "tip": " ".join(L.split(line)[:-1]) if why in ("dizzy", "pain") else ""}
        self.say.append(line)

    def _wait_for_word(self, frame, speaking):
        """No answer isn't a yes. It asks once more, and then only lets it be if they're plainly standing there, or sitting
        on their chair, and nothing was wrong before."""
        t = frame.t
        if speaking:
            self.check["asked"] = t
        quiet, level = t - self.check["asked"], self._level()
        if self.paused == "help":
            # They'd only gone out of the picture, and there they are
            back = self.check["gone"] and level is not None and level > C.SEATED
            self.check["back"] = (self.check.get("back") or t) if back else None
            if back and t - self.check["back"] >= C.BACK_S:
                self._ask_if_all_right(t, line=L.THERE_YOU_ARE)
            elif quiet >= C.HELP_AGAIN_S and self.check["times"] < C.HELP_TIMES:
                self._what_to_do()
                self.check["asked"] = t
        elif t - self.check["since"] >= C.CHECK_GIVE_UP_S and not speaking and self.check["kind"] == "fell":
            self._fell(True)           # no answer to that isn't a no
        elif t - self.check["since"] >= C.CHECK_GIVE_UP_S and not speaking:
            # Someone who has just said they feel unwell may be standing there and still not be able to answer
            if level is not None and level > -C.SEATED and self.check["why"] in ("", "stumble") and self.check["kind"] == "ok" and not self.over:
                self._pause("key")
                self.say.append(L.ALL_RIGHT_QUIET)
            else:
                self._get_help(t)
        elif quiet >= C.CHECK_AGAIN_S:
            self.say.append({"ok": L.ALL_RIGHT_AGAIN, "fell": L.DID_FALL_AGAIN, "breath": L.BREATH_AGAIN}[self.check["kind"]])
            self.check["asked"] = t

    def _fell(self, yes):
        """They're up again, and this is what it was."""
        self.was_down = False
        if yes:
            self._note("fall")
            self._stop_here()
        else:
            self._pause("key")
            self.say.append(L.ALL_RIGHT_YES)

    def _out_of_breath(self, t):
        """What marching is for. It isn't an emergency, unless it doesn't pass."""
        if self.step.phase == "ask" and self.step.choices[1] == "That's enough" and not self.paused:
            self.step.on_key(SKIP, t)  # "if you can still talk easily, would you like another minute?"
        elif self.in_exercise:
            self._pause("key")
            self.say.append(L.BREATH)
            self.breath_at = t + C.BREATH_S
        else:
            self.say.append(L.split(L.BREATH)[0])

    def _unwell(self, t, why):
        """"I'm dizzy", or something hurts: sit down first, and then whether that's enough."""
        self._ask_if_all_right(t, why, L.HURTS_TOO if why == "pain" and self.step.name in exercises.ALL else L.DIZZY)

    def _hurts(self, t):
        """Then that's the end of this exercise. Twice in one day is the end of the day."""
        if self.step.name in exercises.ALL and not self.paused:
            self._note("pain")
            self.scares += 1
            if self.over:
                self._stop_here()
            else:
                self.hush = True
                self.say.append(L.HURTS)
                self._next()
        else:
            self._unwell(t, "pain")

    def _stop_here(self):
        """That's it for today: what was done is kept, and the results say why first."""
        self.hush = True
        self.paused = None
        self.say.append(L.STOP_HERE)
        if not isinstance(self.step, (Results, Goodbye)):
            self._end_early()

    def _leave_it(self):
        """After a stumble: what they did counts, and it goes on with a chair to hold, if they didn't have one."""
        self.paused = None
        if self.leave == "stumble" and self.program is None and self.names is None and not self.cal.hold:
            self._switch(True, L.WOBBLED)
        else:
            self._next()

    def _ask_to_finish(self):
        """Its mark says stop, which can mean "stop this" as well as "that's it for today", and there's no way back from that."""
        self._pause("key")
        self.finishing = True
        self.say.append(L.FINISH_ASK)

    @property
    def asking(self):
        """(which question, how to answer it, which button it is), while Renou waits for an answer. Otherwise None: then they may
        be talking to someone else."""
        step = self.step
        if self.paused == "check":
            return "check", L.YES_OR_NO_AGAIN, L.HELP_PRESS if self.check["kind"] == "ok" else L.YES_OR_NO_PRESS
        if self.paused:
            return ("finish", L.SAY_FINISH, L.GO_ON_PRESS) if self.finishing else ("keep", L.SAY_KEEP, L.KEEP_PRESS) if self.letting_go else None
        if isinstance(step, Who) and step.phase == "running":
            return step.name, L.YES_OR_NO_AGAIN, L.YES_OR_NO_PRESS
        if step.phase == "ask":
            return step.name + str(step.since), L.YES_OR_NO_AGAIN, L.SKIP_PRESS
        if isinstance(step, onboarding.Place) and step.phase == "running":
            return step.name, L.SAY_DONE, L.GO_ON_PRESS
        return None

    def _not_caught(self):
        """They said something while Renou was waiting for an answer, and it wasn't one it knows. First it says what it's
        listening for. The second time it's the buttons, because talking isn't working."""
        if self.asking is None:
            return
        name, words, press = self.asking
        self.unclear = [name, self.unclear[1] + 1 if self.unclear[0] == name else 1]
        if self.unclear[1] <= C.UNCLEAR_TIMES:
            self.say.append(f"{L.UNCLEAR} {words if self.unclear[1] == 1 else press}")

    def _can_say(self):
        """"What can I say?" """
        big, small = buttons(self, scene(self, False))
        always = ["Help"] * (self.paused != "help") + ["Finish"] if ["Finish", "end"] in small else []       # help can be said whether or not it's on the TV
        labels = [label for label, key in [*([big] if big else []), *small] if key != "foot" and label not in ("I need help", "Help", "Finish")]
        yes_or_no = self.asking and self.asking[1] == L.YES_OR_NO_AGAIN
        self.hush = True
        self.say.append(L.can_say(["yes", "no"] if yes_or_no else [*labels, *always]))

    def _get_help(self, t, chest=False):
        why = self.check.get("why", "") if self.paused == "check" else ""
        # Nothing was said, and there was nobody to be seen
        gone = self.paused == "check" and not why and self._level() is None and t - self.check["since"] >= C.CHECK_GIVE_UP_S
        if why == "down":
            self._note("fall")
        self._pause("help")
        self.check = {"since": t, "asked": t, "why": "chest" if chest else why, "kind": "ok", "gone": gone, "times": 0}
        if chest:
            self._note("chest")
        self._what_to_do()

    def _what_to_do(self):
        """Someone still on their feet should sit down first. On the floor, or where it can't tell, they stay put."""
        level = self._level()
        self.check["times"] += 1
        self.check["how"] = "chest" if self.check["why"] == "chest" else "up" if level is not None and level > C.SEATED else "down"
        self.say.append(L.pick(L.HELPS[self.check["how"]], self.cal.alone))

    @property
    def help_now(self):
        """What the TV says to do."""
        return L.HELPS_NOW[self.check.get("how", "down")][L.ALONE if self.cal.alone else L.HELPER]

    def _all_right(self):
        """They say so. If they aren't up, it's believed, but not for ever. Otherwise it waits until they're ready."""
        self.hush = True
        level = self._level()
        if self.in_exercise:
            self._pause("key")
        else:
            self.paused = None
        # Out of sight counts as down, unless they've only said they feel unwell: then it's the end of the session anyway
        unseen = level is None and (not self.over or self.was_down)
        if self.in_exercise and (self.cal.torso or self.cal.front_torso) and (unseen or level is not None and level < -C.SEATED):
            self.recheck = self.t + C.RECHECK_S
            self.say.append(L.STILL_DOWN)
        elif self.over:
            self._stop_here()
        elif self.was_down:
            self._ask_if_all_right(self.t, line=L.DID_FALL, kind="fell")
        else:
            self.say.append(L.AFTER_HURT if self.leave == "pain" else L.AFTER_STUMBLE if self.leave and self.cal.chair else L.ALL_RIGHT_YES)

    def _while_paused(self, frame, speaking):
        """A pause can last as long as they like, but nobody's forgotten in one."""
        t, level = frame.t, self._level()
        if speaking:
            return
        if self.recheck is not None:   # they've said they're all right, and it's not asked again before then
            if level is not None and level > -C.SEATED:
                self.recheck = None
                if self.over:
                    self._stop_here()
                elif self.was_down:
                    self._ask_if_all_right(t, line=L.DID_FALL, kind="fell")
            elif t >= self.recheck:
                self.recheck = None
                self._ask_if_all_right(t)
            return
        if self._on_the_floor(t):
            self._ask_if_all_right(t, "down")
        elif self.breath_at is not None and t >= self.breath_at:
            self._ask_if_all_right(t, line=L.BREATH_BACK, kind="breath")
        elif self.letting_go and t - self.paused_at >= C.LET_GO_S:
            self._resume()
        elif t - self.paused_at >= C.PAUSE_END_S:
            self._end_early()
        elif t - self.paused_at >= C.PAUSE_ASK_S and not self.reminded:
            self.reminded = True
            self.say.append(L.SHUT if self.paused == "covered" else L.LONG_PAUSE)

    def _say_again(self):
        """"Pardon?" While they're moving, what to do. Otherwise the whole of the last thing that was said."""
        step = self.step
        if step.phase == "ready":
            return
        moving = not self.paused and step.name in exercises.ALL and step.phase == "running" and step.hud.caption
        lines = [step.hud.caption] if moving else [step.intro] if not self.paused and step.phase == "listen" else self.heard
        if lines:
            self.hush = True
            self.say += lines

    # ---- with the chair or without it, halfway
    @property
    def can_switch(self):
        """They were asked at the start, so they can change their mind: resting or paused, while there's something left."""
        return (self.program is None and self.names is None and not self.over and self.paused in (None, "key") and (isinstance(self.step, Rest) or self.paused == "key"
                and self.step.name in exercises.ALL and self.step.phase != "outro"))

    def _switch(self, hold, why=""):
        """The other session from here on. What's done is done: nothing they've already done with or without is done again."""
        if self.leave or self.step.result is not None and self.step.complete:                 # a full first minute, say. Half of something is done again, whole
            self._keep_result()
        self.cal.hold, self.paused, self.hush, self.letting_go = hold, None, True, False
        new = self._plan("supported" if hold else "confident")
        twins = {**C.TWINS, **{b: a for a, b in C.TWINS.items()}}
        done = [c for c in self.plan if c.name in self.results]
        left = [c for c in new if c.name in exercises.ALL and c.name not in self.results and twins.get(c.name) not in self.results]
        before = [c for c in new[:new.index(Results)] if c.name not in exercises.ALL]
        self.plan = [*before, *done, *left, Results, Goodbye]
        self.say.append(why or L.SWITCH[L.HOLDING if hold else L.FREE])
        self.suggested = True
        self._enter(len(before) + len(done), rest_first=bool(left))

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
            self._progress()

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
                self.say.append(L.THANKS if self.step.keeps_count else L.AGAIN)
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
        self.body = frame.kp
        if self._glancing and C.FEED_MODE == "video" and frame.image is not None:
            self.glanced = frame.t if frame.bodies is not None else self.glanced
            frame.kp = frame.other = None          # only a glance: no skeletons in a rest or a pause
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
        if self.step.go_back and self.cal.hard < C.HARD_TO_STAND:
            self._enter(self.i - 1)
            return
        if isinstance(self.step, Health) and self.step.gave_up:             # nobody's answering: Renou has its place, so that's done
            self._enter(len(self.plan) - 1)
            return
        if getattr(self.step, "gave_up", False):
            self._reset()
            return
        if isinstance(self.step, Health):
            if self.cal.ask_doctor or self.plan[self.i + 1] is Goodbye:
                self._know(health="ask" if self.cal.ask_doctor else "ok", frame=self.cal.frame)
            self._enter(self.i + 1)
            return
        if isinstance(self.step, Doctor):          # told: that's the end of it
            self.unwell = None
            if self.health == "ask":
                self._know(health="told", frame=self.frame)
            del self.plan[self.i]
            self._enter(self.i)
            return
        if self.cal.hard >= C.HARD_TO_STAND and self.cal.sit_y is not None and self.space == "small" and self.step.name == "stand":
            self.plan.insert(self.i + 1, Seated)
            self._enter(self.i + 1)
            return
        if isinstance(self.step, Seated):
            if self.cal.stay_seated:   # only what can be done sitting down
                self.cal.hold = True
                self.cal.store_seated()
                self._note("seated")
                self.plan = [*self.plan[:self.i + 1], exercises.ALL["arm_raise"], Results, Goodbye]
                self._enter(self.i + 1)
            else:
                del self.plan[self.i]
                self._enter(self.i - 1)
            return
        if isinstance(self.step, Support):
            self.plan = self._plan("supported" if self.cal.hold else "confident")
        self._keep_result()
        if self.i + 1 == len(self.plan):
            if Results in self.plan:
                self.sessions_done += 1
            else:
                self.setups_done += 1
            self._reset()
            return
        tired = rest and self.rest_s > 0 and self.step.name in exercises.ALL
        also = self._leave_out() if self.names is None else ""
        if self.step.name == "balance" and self.program is None and self.names is None and not self.cal.hold and R.wobbly(self.results):
            self._switch(True, L.WOBBLED)
            return
        if (tired and self.program is None and self.names is None and not self.cal.hold and not self.suggested
                and getattr(self.step, "upright", False) and not self.step.complete):
            also, self.suggested = L.SUGGEST_CHAIR, True               # once, after something that was hard to do standing
        self._enter(self.i + 1, rest_first=tired and self.plan[self.i + 1] is not Results, also=also)

    def _know(self, health, frame):
        """What came out of the questions while setting up. It's all that's kept of them."""
        self.health, self.frame = health, frame
        if self.unwell in (None, "health"):
            self.unwell = "health" if health == "ask" else None
        if self.programme:
            self.programme.health, self.programme.frame = health, frame
            self.programme.save()

    def _leave_out(self):
        """In a check-up, what the one before has shown would be too much."""
        if self.program != "checkup":
            return ""
        r, ahead = self.results.get(self.step.name), self.plan[self.i + 1:]
        few = self.step.name == "chair_stand" and r and r["count"] < C.FIVE_MIN_STANDS
        out, line = ((["five_stand"], L.LEFT_FIVE) if few else (["turn", "reach"], L.LEFT_TURN)
                     if self.step.name == "balance" and self.cal.alone and R.wobbly(self.results) else ([], ""))
        if not any(c.name in out for c in ahead):
            return ""
        self.plan = [*self.plan[:self.i + 1], *(c for c in ahead if c.name not in out)]
        return line

    def _end_early(self):
        self._keep_result()
        self.paused, self.finishing = None, False
        self.hush = True
        self._enter(next(i for i, s in enumerate(self.plan) if s in (Results, Goodbye)))

    def _pause(self, why):
        self.paused, self.paused_at, self.reminded, self.recheck = why, self.t, False, None
        self.finishing, self.hush = False, True
        self.breath_at, self.letting_go = None, False
        if why == "covered":
            self.say.append(L.SHUT)

    def _resume(self):
        self.paused, self.finishing = None, False
        self._uncovered_since = None
        self._watch_afresh()
        if self.over:
            self._stop_here()
            return
        if self.leave:
            self._leave_it()
            return
        if self.step.banked:
            self.step.redo()
            return
        # From the top: half an exercise can't be timed
        self._enter(self.i, rest_first=isinstance(self.step, Rest))

    def _key(self, key, frame):
        if key == NEXT:
            if self.can_go_on:
                self._next_session()
        elif isinstance(self.step, Idle):
            if key in (SPACE, WAKE):
                self._begin()
            elif key == MORE:
                used = self.count or self.health or self.programme and self.programme.did
                if not used or self.asked_plus:                      # nobody has used it yet, so that's what it's for
                    self.plus_at = None
                    self.begin_setup()
                else:
                    self.plus_at = self.t
                    self.say.append(L.PLUS_AT_CLOCK)
        elif key == REPEAT:
            self._say_again()
        elif key == OPTIONS:
            self._can_say()
        elif key == SETUP:             # to the first question only, so it's never in the middle of anything
            if self.step.name == "who" and not self.paused:
                self.begin_setup()
                self.hush = True
        elif key == CHEST:
            self._get_help(self.t, chest=True)
        elif key == DIZZY:
            if self.paused != "help":
                self._unwell(self.t, "dizzy")
        elif key == HURTS:
            if self.paused != "help":
                self._hurts(self.t)
        elif key == BREATH:
            if self.paused != "help":
                self._out_of_breath(self.t)
        elif self.paused == "check" and key == MORE and self.check["kind"] != "ok":
            if self.check["kind"] == "fell":
                self._fell(False)
            else:
                self._get_help(self.t, chest=True)                   # it isn't coming back
        elif self.letting_go and key in (SPACE, CHAIR, MORE, FREE):
            if key in (MORE, FREE):
                self._switch(False)
            else:
                self._resume()
                self.say.append(L.KEEP)
        elif key == HELP or key == MORE and self.offers_help:
            if self.paused != "help":
                self._get_help(self.t)
        elif key == MORE and self.in_exercise and not self.paused and not isinstance(self.step, Rest):
            self._ask_if_all_right(self.t, line=L.ALL_RIGHT_AGAIN)       # it can be pressed by mistake, so it asks
        elif key == UNCLEAR:
            self._not_caught()
        elif self.paused in ("check", "help") and key != END:
            if key == SPACE and self.t - self.check["since"] > 0.7:            # not a press that was meant for the exercise
                self._fell(True) if self.check["kind"] == "fell" else self._all_right()
        elif isinstance(self.step, Results):
            if key in (SPACE, SKIP, END):
                self.hush, self.paused = True, None
                self._next()
        elif isinstance(self.step, Goodbye):
            if key in (SPACE, END):
                self.hush, self.paused = True, None
                self._next()
        elif isinstance(self.step, (Who, onboarding.Place)):
            if key == END:
                self.hush = True
                self._reset()
        elif self.in_exercise:
            if key == END:
                if self.paused or self.step.phase == "ask":
                    self._end_early()
                else:
                    self._ask_to_finish()
            elif key == STOP:
                if not self.paused:
                    self._pause("key")
                    self.say.append(L.PAUSED)
            elif key in (CHAIR, FREE) or key == SKIP and self.can_switch and isinstance(self.step, Rest):
                hold = key != FREE     # Skip has nothing else to do in a rest, and a button only ever adds the chair
                if self.can_switch and hold and not self.cal.hold:
                    self._switch(True)
                elif self.can_switch and not hold and self.cal.hold:
                    self._pause("key")
                    self.letting_go = True
                    self.say.append(L.LET_GO)
            elif self.step.phase == "ask" and not self.paused:
                return                     # an answer to the question, for the step itself
            elif key == SKIP and self.can_skip and self.over:
                self._stop_here()
            elif key == SKIP and self.can_skip:
                self.paused = None
                self.hush = True
                self._next(rest=False)     # skipping isn't tiring
                if self.step.name in L.NEXT:
                    self.say.append(coming_up(type(self.step), self.cal))          # no rest to say it in
            elif key == SPACE:
                if isinstance(self.step, Rest) and not self.paused:
                    self.hush = True
                    self._next()
                elif not self.paused:
                    self._pause("key")
                    self.say.append(L.PAUSED)
                elif frame.covered:
                    self.hush = True
                    self.say.append(L.SHUT)
                else:
                    self._resume()

    @property
    def asked_plus(self):
        return self.plus_at is not None and self.t - self.plus_at <= C.PLUS_AGAIN_S

    @property
    def offers_help(self):
        """When the More button gets help at once: while Renou is asking or paused, and whenever something wasn't finished.
        During an exercise it asks first whether that's what they meant."""
        if self.paused:
            return self.paused != "help"
        return not self.paused and self.step.name in exercises.ALL and self.step.phase in ("ask", "outro") and not self.step.complete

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
        said = [L.unless_heard(line, self.hears) for line in self._update(frame, speaking, keys)]
        if said and UNCLEAR not in keys and OPTIONS not in keys:
            self.heard = said
        return said

    def _update(self, frame, speaking, keys):
        self.t = frame.t
        self.hush = False
        self.say = []                  # what the session itself has to say, before the step
        self._who_is_who(frame)
        for key in keys:
            if key in BUTTONS:         # a shaky hand presses twice
                again = self.pressed is not None and 0 <= frame.t - self.pressed < C.PRESS_GAP_S
                if again:
                    continue
                self.pressed = frame.t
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
            if not self.paused:
                self._watch_over(frame)
        elif self.paused in ("check", "help"):
            self._wait_for_word(frame, speaking)
        elif self.paused == "helper":
            self._wait_for_clear(frame, speaking)
        elif self.in_exercise:
            self._while_paused(frame, speaking)
        if self.paused:
            return self.say
        self.step.update(frame, speaking)
        said = [*self.say, *self.step.take_speech()]
        if isinstance(self.step, Meet) and self.step.found is not None and not self.follow.locked and frame.bodies:
            self.follow.lock(frame, self.step.found)
        if self.step.done:
            before = len(self.say)
            self._next()
            said += self.say[before:]
            if self.in_exercise and not self.greeted and not self.cal.fitting:
                self.greeted = True
                said += [L.FIRST_TIME] * self.cal.new + [L.DOCTOR_FIRST] * (self.count == 0 and not self.health)
            if self.step.name in exercises.ALL and not self.warned:
                self.warned = True
                said.append(L.STOP_IF_SEATED if self.cal.stay_seated else L.STOP_IF)
        return said


def speak(voice, session, lines):
    if session.hush:
        voice.hush()
    for line in lines:
        voice.say(line)


# ---- Recording: keypoints, light level, talking and keys, and with a helper the average colour of what each wears.
# No images. It's written before anyone has worked out who's who, so a replay tests that too.
class Recorder:
    def __init__(self, path, space=None, height_cm=None, rest_s=None, helper=None, program="checkup", levels=None):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = path.open("w")
        self.f.write(json.dumps({"space": space or C.SPACE, "height_cm": height_cm, "meet": True,
                                 "rest_s": C.REST_S if rest_s is None else rest_s, "helper": helper,
                                 "program": program, "levels": levels or {}}) + "\n")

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
    KEYS = {ord("n"): NEXT, ord(" "): SPACE, ord("s"): SKIP, ord("b"): FOOT, ord("h"): HELPED, ord("m"): MORE, 27: END, ord("q"): "quit"}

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

    def show(self, frame, session, voice, sim, listening, wait_s, commanding=False, hearing=False):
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

    def __init__(self, port=0, open_window=True, tv=False, test=False):
        from screen import state
        from web import WebScreen
        self.state, self.web = state, WebScreen(port, open_window, tv, test)
        self.tape = None
        self.take_said = self.web.take_said
        self.last = (0, "", "")
        print(f"TV and buttons: {self.web.url}room.html\nTV only:        {self.web.url}")

    @property
    def closed(self):
        return self.web.closed

    def record_with(self, tape):
        self.tape = self.web.tape = tape

    def heard(self, label, key):
        """A command was understood: the TV shows which, so the person knows it worked."""
        self.last = (self.last[0] + 1, key, label)

    def show(self, frame, session, voice, sim, listening, wait_s, commanding=False, hearing=False):
        # The camera picture only leaves this function during a session, when the TV says the camera is on
        watching = C.FEED_MODE == "video" and session.in_exercise and session.paused != "covered" and not frame.covered
        self.web.show(self.state(frame, session, voice, sim, listening, commanding, self.last,
                                 self.tape.status() if self.tape else None, hearing),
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
    if args.test:
        R.FOLDER = FOLDER / "results"  # a sandbox: real people's results are neither used nor changed
    program = "no_chair" if args.no_chair else "checkup" if args.checkup or (args.space or C.SPACE) == "large" else None
    from voice import MIC
    wake = ears = recorder = tape = None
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
                          helper=True if args.sim_helper else None, program=program, programme=Programme(), taped=args.test)
        session.idle_text = "Press the button to start."
        session.idle_foot = "Simulation: press space to start"
    else:
        from chair_check import chair_in_view
        from pose_source import CameraSource
        from voice import Commands, Speaker, WakeWord, open_ears
        source, voice, programme = CameraSource(args.camera), Speaker(), Programme(args.participant)
        if not args.no_mic:
            wake, ears = open_ears(WakeWord), open_ears(Commands)
            if ears:
                ears.quiet_at = lambda: voice.quiet_at

        def save(results):
            try:
                R.save(args.participant, results, session=session.id, events=session.events, about=L.about_session(
                    program == "checkup", session.cal.hold, session.cal.alone, session.cal.stay_seated),
                    number=programme.session)
            except (OSError, ValueError) as e:     # not worth stopping someone's session for
                print(f"Couldn't save the results ({e}).")

        def finished(results):
            print_results(results, session.last)

        session = Session(on_results=finished, on_progress=save, last=programme.last(), space=args.space,
                          height_cm=args.height_cm, past=programme.past(), program=program, programme=programme,
                          planned=R.next_day(args.participant),
                          wobbly=R.wobbly_last_time(args.participant), last_day=R.last_day(args.participant),
                          unwell=R.unwell_last_time(args.participant), taped=args.test, hears=ears is not None)
        if wake is None:
            session.idle_text = "Press the button to start."
        if args.record:
            recorder = Recorder(args.record, args.space, args.height_cm, program=program, levels=programme.levels)

    if args.setup:
        session.begin_setup()
    screen = None
    pending = []
    try:
        screen = PlainWindow() if args.plain else PageWindow(args.port, not args.no_open, args.tv, args.test)
        if args.test:                  # a simulated person has no camera or mic to record
            tape = Tape(mic=not (args.sim or args.no_mic), body=None if args.sim else
                        lambda path: Recorder(path, args.space, args.height_cm, program=program, levels=programme.levels))
            tape.rescue()
            screen.record_with(tape)
            if hasattr(voice, "out"):
                voice.out.tape = tape.voice
            tape.start()
        begun = time.monotonic()
        while not screen.closed:
            idle = session.step.name == "idle"
            if not args.sim:
                # The rest of the time the picture is only shown, or used to check that nothing is in front of the camera
                source.pose_on = session.needs_body or session.glance_due(time.monotonic() - source.start)
                source.people = 1 if session.cal.alone else 2
            available = commands(session, voice.speaking)
            try:                       # the mic is only open while there's something to listen for
                if wake:
                    wake.start() if idle and not voice.speaking else wake.stop()
                if ears:
                    ears.start() if available and not idle else ears.stop()
                MIC.check()
            except Exception as e:
                print(f"Microphone isn't available ({e}). Use the buttons.")
                wake = ears = None
                session.idle_text = "Press the button to start."
                session.hears = False
                if not idle:
                    voice.say(L.MIC_GONE)
            frame = source.read(session) if args.sim else source.read()
            if frame is None:
                print("The camera stopped sending pictures.")
                break
            if args.sim:
                voice.now = frame.t
            said = screen.take_said()
            if wake and idle and wake.take():
                said.append(C.WAKE_PHRASE.lower())
            hits = [available.get(phrase) for phrase in said]
            if ears:
                for utterance in ears.take():
                    hit, unclear = answer(utterance, available, session.asking is not None, voice.echoes)
                    hits.append(hit)
                    if unclear and not voice.speaking:
                        pending.append(UNCLEAR)
            for hit in hits:
                if hit:
                    label, key = hit
                    if key in ("louder", "quieter"):
                        if hasattr(voice, "change_loudness"):
                            voice.change_loudness(1 if key == "louder" else -1)
                        break
                    pending = [*(k for k in pending if k != UNCLEAR), key]
                    screen.heard(label, key)
                    break              # one at a time: the next moment may offer different things
            keys, pending = pending, []
            speaking = voice.speaking
            if tape:
                tape.look(frame, time.monotonic() if args.sim else source.start + frame.t, at_clock=idle)
            for r in filter(None, (recorder, tape and tape.body)):
                r.write(frame, speaking, keys)
            step = session.step
            lines = session.update(frame, speaking, keys)
            speak(voice, session, lines)
            if any(line.startswith(L.UNCLEAR) for line in lines):     # only after a question. Otherwise they may be talking to someone else
                screen.heard("I didn't catch that", UNCLEAR)
            if not args.sim and session.step is not step:      # nothing is being measured yet
                measuring_soon = session.in_exercise and not isinstance(session.step, Rest)
                source.refresh(after=C.TRACKER_TIDY if measuring_soon else 0)
            if not args.sim and session.cal.chair and step.name in ("who", "support") and session.step.name in ("meet", "sit") \
                    and Results in session.plan and not frame.covered:
                if chair_in_view(frame.image) is False:
                    voice.say(L.NO_CHAIR_SEEN)
            wait = max(0.0, frame.t / args.speed - (time.monotonic() - begun)) if args.sim else 0.0
            # In the simulation, commands can be clicked instead of said
            pending = screen.show(frame, session, voice, args.sim, args.sim or wake is not None, wait,
                                  commanding=args.sim or ears is not None, hearing=ears is not None and ears.hearing)
            if "quit" in pending:
                break
            if tape and "tape" in pending:
                tape.toggle()
            if tape and "folder" in pending:
                tape.show()
            pending = [key for key in pending if key not in ("tape", "folder")]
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
        if tape:                       # last, so the camera and the windows are gone while it saves
            tape.close()


def main():
    ap = argparse.ArgumentParser(description="Renou Level 1")
    ap.add_argument("--participant", default="guest", help="an ID such as P01, never a name")
    ap.add_argument("--space", choices=list(C.EXERCISES), default=C.SPACE,
                    help="small: facing Renou, no walking. large: side on, with a 3 m walk")
    ap.add_argument("--checkup", action="store_true",
                    help="the full set of tests, for every few weeks, instead of an everyday session")
    ap.add_argument("--setup", action="store_true", help="find a good place for Renou first. Once is enough, unless it moves")
    ap.add_argument("--no-chair", action="store_true",
                    help="for testing: only the exercises done standing, with no chair in the room")
    ap.add_argument("--height-cm", type=float, metavar="CM", help="the person's height, to show reach in cm")
    ap.add_argument("--camera", type=int, help="camera number from `pose_source.py --list`")
    ap.add_argument("--no-mic", "--no-wake", action="store_true", help="keep the mic off; buttons only")
    ap.add_argument("--tv", action="store_true",
                    help="a TV is plugged in: show Renou full screen on it and the buttons on this Mac")
    ap.add_argument("--test", action="store_true",
                    help="test mode, for the team: record Renou's window, the camera and the microphone in recordings/, "
                         "and keep the results there too, apart from the real ones")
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
    if args.test and args.plain:
        ap.error("--test records the browser page, so leave out --plain")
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
