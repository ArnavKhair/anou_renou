"""When something isn't finished, or isn't as Renou expected: second goes, "are you all right?", honest words, one thing to
practise, changing one's mind about the chair, finding a place for Renou, and sending the results. All with the simulated
person: it shows the rules work as written, not that they suit real people."""
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import exercises  # noqa: E402
import lines as L  # noqa: E402
import results as R  # noqa: E402
import send  # noqa: E402
from app import BREATH, CHAIR, CHEST, DIZZY, END, FREE, HELP, HURTS, MORE, REPEAT, SKIP, SPACE, STOP, UNCLEAR, Session, speak  # noqa: E402
from calibrate import Calibration  # noqa: E402
from exercises.base import Coach  # noqa: E402
from screen import commands, scene, sentence, state, under_the_clock  # noqa: E402
from sim import SimPerson, SimVoice  # noqa: E402


def go(person, names=None, program="confident", act=lambda s, t: [], helper=False, max_s=1500, until=lambda s: False):
    """A session where `act(session, seconds in this scene)` presses the keys. Returns (session, said, results, scenes)."""
    session, voice, out = Session(names, on_results=lambda r: out.append(r), helper=helper, program=program), SimVoice(), []
    keys, was, since, scenes = [SPACE], None, 0.0, []
    while not session.sessions_done and not until(session):
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        s = state(frame, session, voice)               # every moment can be shown
        assert len(s["caption"]) < 125, s["caption"]
        now = session.step.name, s["scene"]
        if now != was:
            was, since = now, frame.t
            scenes.append(now)
        keys = list(act(session, frame.t - since))
        assert frame.t < max_s, now
    return session, [text for _, text in voice.said], out[0] if out else {}, scenes


def press(session, person, key):
    """One press, a moment after any other."""
    for _ in range(int(C.PRESS_GAP_S * 30) + 2):
        session.update(person.read(session))
    return session.update(person.read(session), False, [key])


def say_yes(session, t):
    return [SPACE] if session.step.phase == "ask" and not session.paused and t > 6 else []


# ---- another go
def test_a_short_hold_is_told_straight_and_can_be_tried_again():
    shown = []

    def act(session, t):
        if session.step.name == "balance" and session.step.phase == "outro":
            shown.append((session.step.complete, session.step.hud.caption))
        return say_yes(session, t)
    _, said, out, _ = go(SimPerson(balance_break=(1, 7.7), legs_visible=False), ["balance"], act=act)
    r = out["balance"]
    assert r["unfinished"] and r["passed"] == 1 and 7.0 <= r["holds"][1] < 8.5 and r["tries"] == [1, 2]
    text = " ".join(said)
    assert "You held that for" in text and L.STOPPED_MOVED in text and said.count(L.BALANCE_AGAIN_ASK[L.FREE]) == 1       # only one more go
    assert L.BALANCE_ALL not in text and not any(complete for complete, _ in shown)
    label, value, note, _ = R.rows(out)[0]
    assert value == "1 of 3" and note.startswith("Half step: ") and "of 10 seconds, second try" in note
    assert R.practise(out) == L.PRACTISE["balance"][1]


def test_a_second_go_that_works_carries_on():
    _, said, out, _ = go(SimPerson(balance_break=(1, 5), steadies=True, legs_visible=False), ["balance"], act=say_yes)
    assert out["balance"]["holds"] == [10.0] * 3 and "unfinished" not in out["balance"] and L.THERE_IT_IS in " ".join(said)


@pytest.mark.parametrize("act", [lambda s, t: [], lambda s, t: [SKIP] if s.step.phase == "ask" and t > 3 else []])
def test_no_or_no_answer_means_no(act):
    _, said, out, _ = go(SimPerson(balance_break=(0, 4), legs_visible=False), ["balance"], act=act)
    assert L.BALANCE_STOP in said and out["balance"]["passed"] == 0 and "tries" not in out["balance"]


def test_a_check_up_measures_the_first_go():
    _, said, out, _ = go(SimPerson(balance_break=(1, 4), legs_visible=False), ["balance"], program="checkup", act=say_yes)
    assert L.TRY_AGAIN_ASK not in said and out["balance"]["unfinished"]


@pytest.mark.parametrize("name", ["heel_raise", "side_step", "easy_stand"])
def test_going_on_from_where_they_stopped(name):
    class Rests(SimPerson):                             # does a few, stops, and does the rest when asked
        def _rep(self, step):
            self.gives_up_after = None if step.retried else 4
            super()._rep(step)

        def _chair(self, tau):
            return 0.0 if tau > 2 * self.stand_period and not self.retried else super()._chair(tau)

        def read(self, session):
            self.retried = getattr(session.step, "retried", False)
            return super().read(session)
    _, said, out, _ = go(Rests(legs_visible=False), [name], act=say_yes)
    goal = out[name]["goal"]
    assert out[name]["count"] == goal and "unfinished" not in out[name]
    assert L.so_far(2 if name == "easy_stand" else 4, goal) in " ".join(said) and L.REST_ASK in said


def test_skipping_keeps_what_was_done():
    def act(session, t):
        step = session.step
        return [SKIP] if step.name == "heel_raise" and step.phase == "running" and step.reps() == 6 else []
    session, _, out, _ = go(SimPerson(legs_visible=False), ["heel_raise", "side_step"], act=act)
    assert out["heel_raise"]["count"] == 6 and out["heel_raise"]["unfinished"]
    assert R.rows(out)[0][1] == "6 of 10" and R.summary(out)["did"] == "You tried both, and finished one."


def test_a_pause_doesnt_lose_the_count():
    done = []

    def act(session, t):
        step = session.step
        if step.name == "heel_raise" and not done and step.phase == "running" and step.reps() == 6:
            done.append(1)
            return [SPACE]
        if session.paused == "key" and t > 2:
            return [SPACE]
        return []
    _, said, out, _ = go(SimPerson(legs_visible=False), ["heel_raise"], act=act)
    assert done and out["heel_raise"]["count"] == 10 and said.count(L.fill(L.HEELS[L.FREE], C.REPS)) == 1


# ---- are you all right?
def scared(what, name="balance", act=lambda s, t: [], **kw):
    kw = {"legs_visible": False, **kw}
    return go(SimPerson(scare=(name, 6.0, what), **kw), [name, "arm_raise"], act=act, max_s=400)


@pytest.mark.parametrize("name", ["balance", "heel_raise", "side_step", "back_step", "step_test"])
def test_a_stumble_is_noticed_and_im_all_right_carries_on(name):
    def act(session, t):
        return [SPACE] if session.paused == "check" and t > 3 or session.paused == "key" and t > 4 else []
    saved = []

    def act_(session, t):
        saved.append(list(session.events))
        return act(session, t)
    session, said, out, scenes = scared("stumble", name, act_)
    assert said.count(L.ALL_RIGHT) == 1 and L.AFTER_STUMBLE in said and (name, "help") not in scenes
    assert name in out and out["arm_raise"]           # that one isn't gone back to
    assert (out[name] or {"unfinished": True})["unfinished"] and ["stumble"] in saved


def test_no_answer_from_someone_standing_there_only_waits():
    session, said, _, scenes = go(SimPerson(scare=("heel_raise", 6.0, "stumble"), legs_visible=False), ["heel_raise"],
                                  until=lambda s: s.paused == "key")
    assert L.ALL_RIGHT_AGAIN in said and L.ALL_RIGHT_QUIET in said and ("heel_raise", "help") not in scenes


@pytest.mark.parametrize("what", ["fall", "gone"])
@pytest.mark.parametrize("helper", [True, False])
def test_no_answer_from_someone_who_isnt_gets_the_help_screen(what, helper):
    person = SimPerson(scare=("heel_raise", 6.0, what), legs_visible=False)
    session, said, _, scenes = go(person, ["heel_raise"], helper=helper, until=lambda s: s.paused == "help")
    s = state(person.read(session), session, SimVoice())
    who = L.HELPER if helper else L.ALONE
    assert said[-1] == L.HELP[who] and s["caption"] == " ".join(L.HELP_NOW[who]) and C.EMERGENCY_WRITTEN in s["caption"] and C.EMERGENCY not in s["caption"]
    assert s["button"] == ["I'm all right", "space"] and s["small"] == [["Finish", "end"]]
    for _ in range(int(3 * C.HELP_AGAIN_S * 30)):       # it stays, and says it again
        said += session.update(person.read(session))
    assert session.paused == "help" and said.count(L.HELP[who]) >= 3


def test_saying_no_or_pressing_more_gets_help():
    session, _, _, _ = go(SimPerson(scare=("heel_raise", 6.0, "stumble"), legs_visible=False), ["heel_raise"],
                          until=lambda s: s.paused == "check")
    now = commands(session, False)
    assert now["yes"][1] == "space" and now["no"][1] == now["i need help"][1] == "more"
    press(session, SimPerson(), MORE)
    assert session.paused == "help"


def test_a_press_meant_for_the_exercise_isnt_an_answer():
    person = SimPerson(scare=("heel_raise", 6.0, "stumble"), legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.paused == "check")
    session.update(person.read(session), False, [SPACE])
    assert session.paused == "check"


@pytest.mark.parametrize("program", list(C.SESSIONS))
def test_nobody_is_asked_for_no_reason(program):
    _, said, _, scenes = go(SimPerson(legs_visible=False), program=program)
    assert L.ALL_RIGHT not in said and not {"check", "help"} & {s for _, s in scenes}


def test_help_can_be_asked_for_at_any_time():
    seen = set()

    def act(session, t):
        name = scene(session, False)
        if name != "idle":
            seen.add(name)
            assert "i need help" in commands(session, False), name
        return []
    go(SimPerson(balance_break=(0, 3), legs_visible=False), program="confident", act=act)
    assert {"learn", "place", "go", "ask", "done", "rest", "results", "setup"} <= seen
    session, _, _, _ = go(SimPerson(), ["arm_raise"], until=lambda s: s.step.name == "results")
    session.update(SimPerson().read(session), False, [HELP])
    assert session.paused == "help"


def test_the_controls_are_never_dead_while_someone_is_standing():
    def act(session, t):
        if session.in_exercise:
            s = state(person.read(session), session, SimVoice())
            assert ["Finish", "end"] in s["small"], s["scene"]
            assert (["I need help", "more"] in s["small"]) == (s["scene"] in ("ask", "done") and not session.step.complete)
        return []
    person = SimPerson(balance_break=(1, 4), legs_visible=False)
    go(person, ["heel_raise", "balance"], act=act)


# ---- only what it saw
def test_well_done_for_sitting_down_only_when_it_saw_that():
    said = go(SimPerson(), ["arm_raise"])[1]
    assert L.SAT in said and L.SAT_MAYBE not in said
    # Legs in view, and plainly still standing: it waits and says so
    person = SimPerson(stands_when_asked_to_sit=True, legs_visible=True)

    def act(session, t):
        person.misheard = person.misheard and t < 26
        return []
    said = go(person, ["arm_raise"], act=act)[1]
    assert said.index(L.STILL_STANDING) < said.index(L.SAT) and L.NO_RISE not in said


def test_someone_slow_to_stand_isnt_sent_back():
    class Slow(SimPerson):
        def _towards(self, target, speed=1.2):
            if target != 1.0 or self.t > 38:
                super()._towards(target, speed)
    said = go(Slow(legs_visible=False), ["arm_raise"])[1]
    assert L.UP_WHEN_READY in said and L.NO_RISE not in said and L.SEATED not in said


def test_lifting_the_arms_before_go_counts():
    class Keen(SimPerson):
        def _body(self, session):
            step = session.step
            kp = super()._body(session)
            if step.name == "arm_raise" and step.phase == "listen":
                self.keen = getattr(self, "keen", 0) + 1
                self.arm = (150.0, 150.0)
                return self._hide(self._front(0.0, 0.0))
            return kp
    _, said, out, _ = go(Keen(legs_visible=False), ["arm_raise"])
    assert out["arm_raise"]["left"] and L.GO not in said


# ---- one thing at a time
def test_leaning_gets_one_cue_then_a_kind_word():
    _, said, out, _ = go(SimPerson(sideways=32, legs_visible=False), ["side_step"])
    assert said.count(L.CUES["lean"][0]) == 1 and said.count(L.BETTER) == 1
    assert said.index(L.CUES["lean"][0]) < said.index(L.BETTER) and out["side_step"]["count"] == 10
    assert R.practise(out) == L.PRACTISE["lean"]


def test_done_well_theres_nothing_to_correct():
    for program in C.SESSIONS:
        said = go(SimPerson(legs_visible=False), program=program)[1]
        assert not set(said) & {*L.CUES["lean"], L.CUES["drop"], L.CUES["plop"], L.BETTER}


def test_cues_dont_pile_up():
    class Step:
        said = []

        def say(self, line):
            self.said.append(line)
    coach, step = Coach(s := Step()), Step
    for t in range(0, 60, 2):
        coach.rep(float(t), {"drop": True}, speaking=False)
    assert s.said == [L.CUES["drop"]] * C.CUE_TIMES


# ---- with the chair, or without
def test_the_cards_say_what_the_difference_is():
    person, session, keys = SimPerson(), Session(program=None, helper=False), [SPACE]
    while session.step.name != "support":
        session.update(person.read(session), False, keys)
        keys = []
    s = state(person.read(session), session, SimVoice())
    assert s["about_cards"] == ["6 exercises|about 10 minutes", "8 exercises|about 14 minutes"]


@pytest.mark.parametrize("start, key, after", [(MORE, CHAIR, 2), (SPACE, FREE, 2), (MORE, CHAIR, 5)])
def test_changing_ones_mind_in_a_rest(start, key, after):
    did = []

    def act(session, t):
        if session.step.name == "support" and session.step.phase == "running":
            return [start]
        if session.step.name == "rest" and len(session.results) == after and not did:
            did.append(list(session.results))
            assert session.can_switch
            return [key]
        return [MORE] if session.letting_go and t > 3 else []         # giving the chair up is asked once more
    session, said, out, _ = go(SimPerson(legs_visible=False), program=None, act=act)
    assert did and list(out)[:after] == did[0] and all(out.values())
    assert not any(a in out and b in out for a, b in C.TWINS.items())          # nothing twice
    want = C.SESSIONS["supported" if key == CHAIR else "confident"]
    assert set(want) - set(out) <= {*C.TWINS, *C.TWINS.values()} and L.SWITCH[L.HOLDING if key == CHAIR else L.FREE] in said
    held = [name for name in list(out)[after:] if exercises.ALL[name].can_hold]
    assert held and all(out[name].get("held", False) == (key == CHAIR) for name in held)


def test_asking_for_the_chair_while_paused_does_that_one_again_with_it():
    did = []

    def act(session, t):
        step = session.step
        if step.name == "support" and step.phase == "running":
            return [MORE]
        if step.name == "heel_raise" and step.phase == "running" and not (session.cal.hold or session.paused) and step.reps() == 3:
            return [SPACE]
        if session.paused == "key" and not did:
            did.append(1)
            assert ["With my chair", "chair"] in state(SimPerson().read(session), session, SimVoice())["small"]
            return [CHAIR]
        return []
    _, _, out, _ = go(SimPerson(legs_visible=False), program=None, act=lambda s, t: act(s, t))
    assert did and out["heel_raise"]["held"] and out["heel_raise"]["count"] == 10


def test_the_chair_is_suggested_once_after_something_hard():
    act = lambda s, t: [MORE] if s.step.name == "support" and s.step.phase == "running" else []        # noqa: E731
    _, said, _, _ = go(SimPerson(balance_break=(2, 3), side=0.1, legs_visible=False), program=None, act=act)
    assert sum(L.SUGGEST_CHAIR in text for text in said) == 1


# ---- after round two of the reviews: what someone older, on their own, would run into
@pytest.mark.parametrize("step", ["rest", "easy_stand", "heel_raise", "reach", "balance"])
def test_lying_on_the_floor_is_noticed_whatever_theyre_doing(step):
    names = ["arm_raise", step] if step != "rest" else ["heel_raise", "side_step"]
    _, said, _, _ = go(SimPerson(scare=(step, 5.0, "fall"), legs_visible=False), names, until=lambda s: s.paused == "help")
    assert L.ALL_RIGHT in said and L.ALL_RIGHT_AGAIN in said and said[-1] == L.HELP[L.ALONE]


def test_lying_on_the_floor_in_a_pause():
    person = SimPerson(legs_visible=False)
    act = lambda s, t: [SPACE] if s.step.name == "heel_raise" and s.step.phase == "running" and s.step.reps() == 2 and not s.paused else []  # noqa: E731
    session, _, _, _ = go(person, ["heel_raise"], act=act, until=lambda s: s.paused == "key")
    person.scare, said = ("heel_raise", 0.0, "fall"), []
    for _ in range(30 * 8):
        said += session.update(person.read(session))
    assert L.ALL_RIGHT in said and session.paused == "check"


def fallen():
    person = SimPerson(scare=("heel_raise", 6.0, "fall"), legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.paused == "check" and s.t - s.check["since"] > 2)
    return person, session


def test_yes_and_the_big_button_always_mean_the_same():
    """There's only one question, "are you all right?", so yes can't be taken for its opposite."""
    person, session = fallen()
    now = commands(session, False)
    assert now["yes"][1] == SPACE and now["no"][1] == MORE and now["i'm all right"][1] == SPACE and now["help"][1] == MORE
    session.update(person.read(session), False, [MORE])
    assert session.paused == "help"


def test_all_right_from_the_floor_is_asked_again():
    person, session = fallen()
    assert L.STILL_DOWN in session.update(person.read(session), False, [SPACE]) and session.paused == "key"
    said = []
    for _ in range(int(30 * (C.RECHECK_S + 2))):
        said += session.update(person.read(session))
    assert L.ALL_RIGHT in said and session.paused in ("check", "help")
    # Up again: was that a fall?
    person, session = fallen()
    session.update(person.read(session), False, [SPACE])
    person.scare, person.scared, said = None, None, []
    for _ in range(int(30 * (C.RECHECK_S + 2))):
        said += session.update(person.read(session))
    assert L.DID_FALL in said and L.ALL_RIGHT not in said and session.step.name == "results"           # no answer isn't a no
    assert session.step.summary["event"] == L.EVENTS["fall"]


@pytest.mark.parametrize("fell", [True, False])
def test_a_shoelace_isnt_a_fall(fell):
    person, session = fallen()
    session.update(person.read(session), False, [SPACE])
    person.scare = person.scared = None
    while not (session.paused == "check" and session.check["kind"] == "fell"):
        session.update(person.read(session))
        assert session.paused
    for _ in range(30):
        session.update(person.read(session))
    now = commands(session, False)
    assert now["yes"][1] == now["i fell"][1] == SPACE and now["no"][1] == now["i didn't fall"][1] == MORE
    said = press(session, person, SPACE if fell else MORE)
    assert session.events == (["fall"] if fell else []) and (L.STOP_HERE if fell else L.ALL_RIGHT_YES) in said and session.over == fell


@pytest.mark.parametrize("seconds", [0.6, 1.0, 1.5, 3.0])
@pytest.mark.parametrize("step", ["step_test", "heel_raise"])
def test_sitting_down_is_only_a_rest(step, seconds):
    session, said, _, scenes = go(SimPerson(scare=(step, 12.0, "sits", seconds), legs_visible=False), [step],
                                  until=lambda s: s.paused is not None)
    assert session.paused == "key" and said[-1] == L.SAT_DOWN and L.ALL_RIGHT not in said and not session.events


def test_a_pause_isnt_for_ever():
    person = SimPerson(legs_visible=False)
    act = lambda s, t: [SPACE] if s.step.name == "heel_raise" and s.step.phase == "running" and s.step.reps() == 4 and not s.paused else []  # noqa: E731
    session, _, _, _ = go(person, ["heel_raise", "side_step"], act=act, until=lambda s: s.paused == "key")
    said, begun = [], session.t
    while session.paused:
        said += session.update(person.read(session))
        assert session.t - begun < C.PAUSE_END_S + 5
    assert said.count(L.LONG_PAUSE) == 1 and session.step.name == "results" and session.results["heel_raise"]["count"] == 4


def test_say_that_again():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.step.name == "heel_raise" and s.step.phase == "listen")
    assert commands(session, False)["pardon"][1] == REPEAT
    assert session.step.intro in session.update(person.read(session), False, [REPEAT])
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.step.name == "heel_raise" and s.step.phase == "running" and s.step.reps() == 1)
    assert L.HEELS_NOW in session.update(person.read(session), False, [REPEAT]) and session.step.reps() == 1     # the count goes on


def test_dizzy():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.step.name == "heel_raise" and s.step.phase == "running")
    assert commands(session, False)["i'm dizzy"][1] == DIZZY
    assert session.update(person.read(session), False, [DIZZY]) == [L.DIZZY] and session.paused == "check"


def test_a_call_for_help_is_never_taken_for_an_echo():
    import voice as V
    for phrase in ("help", "help me", "i've fallen", "i need help"):
        assert V.calls_for_help(phrase)
    assert not V.calls_for_help("skip") and C.HELP_CONFIDENCE < C.COMMAND_CONFIDENCE


def test_nobody_is_asked_to_open_or_close_the_cover():
    """Starting the program is turning Renou on, and its camera opens by itself."""
    assert not [line for line in L.fixed() if "cover" in line.lower()]
    for begin in (lambda s: s._begin(), lambda s: s.begin_setup()):
        session = Session(program=None, count=0)
        begin(session)
        assert not {"uncover", "cover"} & {cls.name for cls in session.plan}
    person, session = SimPerson(legs_visible=False), Session(program=None)
    assert not person.read(session).covered and session.step.name == "idle"
    session.update(person.read(session), False, [SPACE])
    assert session.step.name == "who"                                  # the first thing after Start is the first question


def test_what_the_camera_is_for_is_said_before_the_first_question():
    for count, new in ((0, True), (2, True), (3, False)):
        session = Session(program=None, count=count)
        said = session.update(SimPerson(legs_visible=False).read(session), False, [SPACE])
        assert len(said) == 1 and (L.WATCHING in said[0]) == new and L.split(said[0])[-1] == "Are you on your own today?"


def test_a_camera_that_cant_see_from_the_start_says_so():
    """The Mac's own cover is still shut, say. Nobody was asked about it, so it has to come up by itself."""
    class Blocked(SimPerson):
        blocked = True

        def _covered(self, session):
            return self.blocked
    person = Blocked(legs_visible=False)
    session, said, _, _ = go(person, ["arm_raise"], until=lambda s: s.paused == "covered")
    assert said[-1] == L.SHUT and session.step.name in ("meet", "sit")
    person.blocked = False
    for _ in range(int(C.COVER_HOLD_S * 30) + 3):
        session.update(person.read(session))
    assert not session.paused


def test_the_goodbye_goes_by_itself():
    person = SimPerson(legs_visible=False)
    session, said, _, _ = go(person, ["arm_raise"], until=lambda s: s.step.name == "goodbye",
                          act=lambda s, t: [END] if s.step.name == "results" else [])
    begun = session.t
    while session.step.name == "goodbye":
        assert not session.update(person.read(session))
    assert said[-1] == L.GOODBYE and session.step.name == "idle" and session.t - begun == pytest.approx(C.GOODBYE_S, abs=0.2)


def test_the_planned_day_is_under_the_clock():
    from datetime import date
    session = Session(["arm_raise"], program="confident")
    say = lambda today: under_the_clock(session, today)          # noqa: E731
    assert say(date(2026, 12, 28)) == L.ANY_DAY
    session.planned = date(2026, 12, 30)
    assert say(date(2026, 12, 28)) == "Next time: Wednesday." and say(date(2026, 12, 30)) == L.TODAY
    assert say(date(2027, 1, 4)) == L.READY_WHEN_YOU_ARE               # a missed day isn't held against them


def test_one_leg_is_only_for_a_check_up_with_someone_there():
    for program, helper, want in (("confident", True, 3), ("supported", True, 3), ("checkup", True, 4), ("checkup", False, 3)):
        _, said, out, _ = go(SimPerson(legs_visible=False), ["balance"], program=program, helper=helper)
        assert len(out["balance"]["holds"]) == want and any(L.STANCES[3] in text for text in said) == (want == 4)


# ---- after round three: without hearing it, without seeing it, without being understood, without standing up
def running(name, reps=2):
    return lambda s: s.step.name == name and s.step.phase == "running" and s.step.reps() >= reps


def test_a_pause_says_so_and_how_to_go_on():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=running("heel_raise"))
    assert press(session, person, SPACE) == [L.PAUSED] and "carry on" in L.PAUSED


def test_a_blocked_camera_is_mentioned_and_the_big_button_isnt_dead():
    person = SimPerson(cover_at=("heel_raise", 5, 20), legs_visible=False)
    session, said, _, _ = go(person, ["heel_raise"], until=lambda s: s.paused == "covered")
    assert said[-1] == L.SHUT
    s = state(person.read(session), session, SimVoice())
    assert s["button"] is None and s["caption"] == L.SHUT
    assert press(session, person, SPACE) == [L.SHUT] and session.paused == "covered"


def test_the_stop_mark_asks_before_it_ends_the_day():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise", "side_step"], until=running("heel_raise"))
    assert press(session, person, END) == [L.FINISH_ASK]
    now = commands(session, False)
    assert now["finish"] == ["Finish", "end"] and now["carry on"][1] == SPACE and now["yes"] == now["no"] == ["Say that again", "repeat"]
    press(session, person, SPACE)                                    # no: carry on, with the count as it was
    assert not session.paused and session.step.name == "heel_raise" and session.step.reps() >= 2
    press(session, person, END), press(session, person, END)
    assert session.step.name == "results"


def test_a_shaky_hand():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise", "side_step", "back_step"], until=running("heel_raise"))
    session.update(person.read(session), False, [SKIP])
    session.update(person.read(session), False, [SKIP])
    assert session.step.name in ("rest", "side_step") and list(session.results) == ["heel_raise"]


def test_help_has_a_button_whatever_theyre_doing():
    person, seen = SimPerson(legs_visible=False), set()

    def act(session, t):
        s = state(person.read(session), session, SimVoice())
        if session.in_exercise and s["scene"] not in ("rest", "ask"):
            seen.add(s["scene"])
            assert [key for label, key in s["small"] if label in ("Help", "I need help")] == [MORE], s["scene"]
        return []
    go(person, ["arm_raise", "heel_raise"], act=act)
    assert {"setup", "learn", "place", "ready", "go", "done"} <= seen
    session, _, _, _ = go(person, ["heel_raise"], until=running("heel_raise"))
    assert press(session, person, MORE) == [L.ALL_RIGHT_AGAIN] and session.paused == "check"           # not the alarm yet: it may be a slip
    assert commands(session, False)["help"][1] == MORE
    press(session, person, MORE)
    assert session.paused == "help"


def test_a_rest_can_be_stopped_and_the_chair_has_a_button():
    act = lambda s, t: [MORE] if s.step.name == "support" and s.step.phase == "running" else []        # noqa: E731
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, program=None, act=act, until=lambda s: s.step.name == "rest" and s.can_switch)
    now = commands(session, False)
    assert now["stop"][1] == STOP and now["with my chair"] == ["With my chair", "skip"]
    assert press(session, person, STOP) == [L.PAUSED]
    press(session, person, SPACE)
    assert L.SWITCH[L.HOLDING] in press(session, person, SKIP) and session.cal.hold
    before = session.step.seconds
    assert press(session, person, MORE) == [L.MORE_REST] and session.step.seconds == before + C.MORE_REST_S


def test_stop_means_something_at_every_moment():
    def act(session, t):
        name = scene(session, False)
        assert name in ("idle", "check", "help") or "stop" in commands(session, False), name
        return [SPACE] if session.step.name in ("who", "support") and session.step.phase == "running" else []
    go(SimPerson(balance_break=(1, 4), legs_visible=False), program=None, helper=None, act=act)


@pytest.mark.parametrize("stay", [True, False])
def test_not_a_day_for_standing(stay):
    person, asked = SimPerson(cant_stand=True, legs_visible=False), []

    def act(session, t):
        if session.step.name != "seated" or session.step.phase != "running":
            return []
        asked.append(session.t)
        person.cant_stand = stay                                     # "I'll try again", and this time it works
        return [SPACE if stay else MORE]
    session, said, out, _ = go(person, act=act)
    assert asked and asked[0] < 120 and sum(text in (L.NO_RISE, L.UP_WHEN_READY) for text in said) <= 4
    if stay:
        assert list(out) == ["arm_raise"] and out["arm_raise"]["left"] > 100 and L.ARMS_STAY in said and L.STOP_IF_SEATED in said and L.STOP_IF not in said
        assert L.DID_SEATED in " ".join(said)
    else:
        assert list(out) == C.SESSIONS["confident"] and all(out.values())


def test_standing_is_only_asked_about_when_it_has_to_be():
    for person in (SimPerson(legs_visible=False), SimPerson(stands_when_asked_to_sit=True, legs_visible=False)):
        assert L.SEATED not in go(person, ["arm_raise"])[1]


def test_stiff_shoulders_have_a_best_too():
    _, said, out, _ = go(SimPerson(arms=(50, 45), legs_visible=False), ["arm_raise"])
    assert 40 <= out["arm_raise"]["left"] <= 52 and not out["arm_raise"].get("unfinished")
    assert L.ARMS_SOME in said and L.SAW_NONE not in said
    _, said, out, _ = go(SimPerson(arms=(150, 12), legs_visible=False), ["arm_raise"])            # one arm is fine too
    assert out["arm_raise"]["left"] > 130 and L.ARMS_DONE in said


def test_one_hand_that_cant_hold_on():
    """Halfway through the side steps. Five on the one side is all of it, then."""
    act = lambda s, t: [SKIP] if s.step.name == "side_step" and getattr(s.step, "swap", None) == "move" and t > 5 else []    # noqa: E731
    _, _, out, _ = go(SimPerson(legs_visible=False), ["side_step"], program="supported", act=act)
    assert (out["side_step"]["count"], out["side_step"]["goal"]) == (5, 5) and not out["side_step"].get("unfinished")


def test_the_second_side_begins_as_clearly_as_the_first():
    looks, person = [], SimPerson(legs_visible=False)

    def act(session, t):
        if session.step.name == "side_step" and session.step.phase == "running":
            s = state(person.read(session), session, SimVoice())
            look = "go" if s.get("go") and s["go"][1] < 1.5 else "dark" if s["moving"] else "light"
            if not looks or looks[-1] != look:
                looks.append(look)
        return []
    go(person, ["side_step"], program="supported", act=act)
    assert looks == ["go", "dark", "light", "go", "dark"]


def test_counted_out_loud():
    _, said, _, _ = go(SimPerson(legs_visible=False), ["heel_raise", "balance"])
    assert [text for text in said if text in {L.count(n) for n in range(1, 11)}] == [L.count(n) for n in (1, 2, 3, 4, 6, 7, 8, 9)] and L.fill(L.REPS_HALFWAY, C.REPS) in said
    assert said.count(L.HOLD_HALF) == said.count(L.HOLD_NEARLY) == 3


def test_losing_the_thread():
    _, said, _, _ = go(SimPerson(gives_up_after=4, legs_visible=False), ["heel_raise"])
    assert said.index(L.HEELS_NOW + ".") < said.index(L.so_far(4, 10)) and said.count(L.HEELS_NOW + ".") == 1


def test_a_question_is_asked_twice_and_names_the_buttons():
    begun = []

    def act(session, t):
        if session.step.phase == "ask":
            begun.append(session.t)
        return []
    _, said, _, _ = go(SimPerson(balance_break=(0, 4), legs_visible=False), ["balance"], act=act)
    assert said.count(L.ASK_AGAIN) == 1 and begun[-1] - begun[0] > C.ASK_AGAIN_S + C.TRY_AGAIN_WAIT_S


def test_not_understood():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], helper=None, until=lambda s: s.step.name == "who" and s.step.phase == "running")
    said = [session.update(person.read(session), False, [UNCLEAR]) for _ in range(4)]
    assert said == [[f"{L.UNCLEAR} {L.YES_OR_NO_AGAIN}"], [f"{L.UNCLEAR} {L.YES_OR_NO_PRESS}"], [], []]        # the buttons are the way out, and then it leaves it
    session, _, _, _ = go(person, ["heel_raise"], until=running("heel_raise"))
    assert session.update(person.read(session), False, [UNCLEAR]) == []        # talking to someone else isn't a wrong answer


def test_everything_said_can_be_read():
    """What Renou says is on the TV while it says it, in the moments that aren't for moving."""
    for person, names, act in ((SimPerson(legs_visible=False), None, lambda s, t: []),
                               (SimPerson(balance_break=(0, 3), legs_visible=False), ["balance", "arm_raise"], lambda s, t: [DIZZY] if s.step.name == "arm_raise" and s.step.phase == "listen" and not s.paused else [])):
        session = Session(names, helper=False, program="confident", new=True)
        voice, keys, missing, since = SimVoice(), [SPACE], set(), 0.0
        while not session.sessions_done and not (session.paused == "check" and session.t - since > 9):
            since = since if session.paused == "check" else session.t
            frame = person.read(session)
            voice.now = frame.t
            speak(voice, session, session.update(frame, voice.speaking, keys))
            s = state(frame, session, voice)
            now = sentence(*voice.line) if voice.speaking else ""
            shown = " ".join([s["caption"], s["hint"], s.get("also", ""), s["title"], " ".join(map(str, s.get("summary", {}).values()))])
            if now and s["scene"] not in ("go", "ready", "who", "results") and now not in shown:
                missing.add((s["scene"], now))
            keys = list(act(session, frame.t))
        assert not missing


def test_louder_and_quieter(tmp_path, monkeypatch):
    import voice as V
    monkeypatch.setattr(V, "LOUDNESS_FILE", tmp_path / "loudness.txt")
    ears = V.Speaker.__new__(V.Speaker)
    ears.loudness, said = V.remembered_loudness(), []
    ears.hush, ears.say = lambda: None, said.append
    assert C.LOUDNESS[ears.loudness] == 1.0
    ears.change_loudness(1)
    assert C.LOUDNESS[V.remembered_loudness()] > 1 and said == [L.LOUDNESS]
    for _ in range(9):
        ears.change_loudness(-1)
    assert V.remembered_loudness() == 0
    tone = (np.sin(np.arange(2400) / 8) * 20000).astype(np.int16)
    much = V.louder(tone, 3.0)
    assert abs(much.astype(int)).max() < 32767 and np.sqrt(np.mean(much.astype(float) ** 2)) > np.sqrt(np.mean(tone.astype(float) ** 2))
    assert (V.louder(tone, 1.0) == tone).all()


# ---- finding a place for Renou
def place(person, max_s=240):
    session, voice, keys, seen = Session(program=None), SimVoice(), [MORE], []
    while not session.setups_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        s = state(frame, session, voice)
        asked = session.step.phase == "running" and not voice.speaking
        keys = [SPACE] if session.step.name == "where" and asked else [MORE] if s["scene"] == "health" and asked else []
        if s["step"] != (seen[-1] if seen else None):
            seen.append(s["step"])
        assert frame.t < max_s, session.step.name
    return session, [text for _, text in voice.said], seen


@pytest.mark.parametrize("picture, line", [((0.0, 1.0), None), ((0.4, 1.0), L.FIT_RIGHT), ((-0.4, 1.0), L.FIT_LEFT),
                                           ((0.0, 0.6), L.FIT_CLOSER), ((0.0, 1.7), L.FIT_BACK)])
def test_finding_a_place(picture, line):
    session, said, seen = place(SimPerson(picture=picture, legs_visible=False))
    assert seen == ["where", "fit_stand", "fit_arms", "fit_sit", "fit_voice", *(f"health{i}" for i in range(1, 5)), "goodbye", "idle"]
    assert L.VOICE_NOT_HEARD in said and L.GOODBYE_SETUP in said and L.GOODBYE not in said
    assert L.FIT_DONE in said and (line in said if line else not set(said) & {L.FIT_RIGHT, L.FIT_LEFT, L.FIT_CLOSER, L.FIT_BACK})
    assert not session.sessions_done and not session.results


def test_setting_up_is_never_part_of_a_session():
    for program in (None, "checkup", "no_chair", *C.SESSIONS):
        assert not {"where", "fit_stand", "fit_arms", "fit_sit"} & {s.name for s in Session(program=program).plan}


# ---- the end
def test_the_summary():
    ok = {"confidence": "medium", "why": "", "method": "upper_body", "discuss": False}
    out = {"chair_stand": {**ok, "count": 12}, "side_step": {**ok, "count": 10, "goal": 10, "cues": {"lean": 2}}, "turn": None}
    s = R.summary(out, R.remember({}, {"chair_stand": {**ok, "count": 10}}), total=8, today=datetime(2026, 12, 30))
    assert s["did"] == "You did two of today's eight exercises." and s["better"] == "Stand and sit: 2 stands more than last time."
    assert s["practise"] == L.PRACTISE["lean"] and s["next"] == "Let's do this again on Friday."
    assert all(s[part] in R.spoken(s) for part in ("did", "better", "practise", "next")) and s["when"] == "Next time: Friday"
    assert R.summary({"turn": None})["did"] == L.RESULTS_NONE and R.spoken(R.summary({})) == L.RESULTS_NONE


def test_a_phone_can_read_the_results():
    _, _, out, _ = go(SimPerson(legs_visible=False), program="supported")
    text = send.message(R.summary(out), R.rows(out))
    rows = send.square(text)
    image = np.array([[0 if v == "1" else 255 for v in row] for row in rows], np.uint8)
    image = cv2.resize(np.pad(image, 4, constant_values=255), None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
    link = cv2.QRCodeDetector().detectAndDecode(image)[0]
    assert link.startswith("mailto:?subject=") and "Heel%20raises:%2010%20of%2010" in link and len(rows) <= 81


def test_sending_is_a_choice():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["arm_raise"], until=lambda s: s.step.name == "results")
    voice = SimVoice()
    show = lambda: state(person.read(session), session, voice)           # noqa: E731
    session.update(person.read(session))
    assert show()["square"] is None and ["Send", "more"] in show()["small"]
    assert session.update(person.read(session), False, [MORE]) == [L.SEND]
    assert show()["square"] and ["Go back", "more"] in show()["small"]
    press(session, person, MORE)
    assert show()["square"] is None
    press(session, person, END)
    assert session.step.name == "goodbye"


# ---- after round four of the reviews: what a physiotherapist would stop for
def reported(key, name="heel_raise", names=None, answer=True, person=None, **kw):
    """A session where something is said halfway through one exercise, and then that they're all right."""
    done = []

    def act(session, t):
        step = session.step
        if step.name == name and step.phase == "running" and not session.paused and not done and t > 5:
            done.append(1)
            return [key]
        if step.name == "support" and step.phase == "running":
            return [MORE]
        return [SPACE] if answer and session.paused in ("check", "help") and t > 3 else []
    return go(person or SimPerson(legs_visible=False), names, act=act, **kw)


@pytest.mark.parametrize("key, event", [(DIZZY, "dizzy"), (CHEST, "chest")])
def test_feeling_unwell_is_the_end_of_the_day(key, event):
    session, said, out, _ = reported(key, program=None)
    text = " ".join(said)
    assert L.STOP_HERE in said and list(out)[-1] == "heel_raise" and out["arm_raise"]
    assert L.EVENTS[event] in text and text.index(L.EVENTS[event]) < text.index("You tried")
    assert "do this again on" not in text and L.PRACTISE_LEAD not in text and L.GOODBYE_LATER in text and L.GOODBYE not in text and session.planned is None


@pytest.mark.parametrize("helper", [True, False])
def test_a_chest_that_hurts_gets_help_at_once(helper):
    person = SimPerson(legs_visible=False)
    session, said, _, _ = reported(CHEST, answer=False, helper=helper, until=lambda s: s.paused == "help")
    who = L.HELPER if helper else L.ALONE
    assert said[-1] == L.HELP_CHEST[who] and L.ALL_RIGHT not in said and state(person.read(session), session, SimVoice())["help"] == L.HELPS_NOW["chest"][who]


def test_chest_dizzy_and_hurting_can_be_said_at_every_moment():
    def act(session, t):
        now = commands(session, False)
        assert session.step.name == "idle" or {"chest pain", "i'm dizzy", "it hurts"} <= set(now)
        return [SPACE] if session.step.name in ("who", "support") and session.step.phase == "running" else []
    go(SimPerson(balance_break=(1, 4), legs_visible=False), program=None, helper=None, act=act)


def test_dizzy_and_then_silence_is_never_taken_for_all_right():
    session, said, _, _ = reported(DIZZY, answer=False, until=lambda s: s.paused in ("key", "help"))
    assert session.paused == "help" and said[-1] == L.HELP_UP[L.ALONE]             # still on their feet, so first of all: sit down


def test_dizzy_on_the_results_screen_changes_them():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["arm_raise"], until=lambda s: s.step.name == "results" and s.step.phase == "running")
    assert session.planned and L.DAYS[session.planned.weekday()] in session.step.summary["when"]
    assert press(session, person, DIZZY)[0] == L.DIZZY
    for _ in range(30):
        session.update(person.read(session))
    press(session, person, SPACE)
    s = state(person.read(session), session, SimVoice())
    assert s["scene"] == "results" and s["summary"]["event"] == L.EVENTS["dizzy"] and not s["summary"]["when"] and session.planned is None


def test_something_that_hurts_is_left_and_twice_is_enough():
    session, said, out, _ = reported(HURTS, names=["heel_raise", "side_step"])
    assert L.HURTS in said and L.EVENTS["pain"] in " ".join(said) and out["heel_raise"]["unfinished"] and out["side_step"]["count"] == 10
    times = []

    def act(session, t):
        if session.step.name in ("heel_raise", "side_step") and session.step.phase == "running" and t > 5 and session.step.name not in times:
            times.append(session.step.name)
            return [HURTS]
        return []
    session, said, out, _ = go(SimPerson(legs_visible=False), ["heel_raise", "side_step", "arm_raise"], act=act)
    assert "arm_raise" not in out and said.count(L.HURTS) == 1 and L.STOP_HERE in said


def test_after_a_stumble_the_chair_is_there_to_hold():
    def act(session, t):
        if session.step.name == "support" and session.step.phase == "running":
            return [MORE]
        return [SPACE] if session.paused == "check" and t > 3 or session.paused == "key" and t > 4 else []
    session, said, out, _ = go(SimPerson(scare=("heel_raise", 6.0, "stumble"), legs_visible=False), program=None, act=act)
    assert any(L.WOBBLED in text for text in said) and "back_step" not in out and "turn" not in out
    assert out["balance"]["held"] and out["side_step"]["held"] and session.wobbly
    assert L.EVENTS["stumble"].split(". ")[0] in " ".join(said)


@pytest.mark.parametrize("stage, chair", [(0, True), (1, True), (2, False)])
def test_not_steady_enough_to_stand_free(stage, chair):
    act = lambda s, t: [MORE] if s.step.name == "support" and s.step.phase == "running" else []        # noqa: E731
    session, said, out, _ = go(SimPerson(balance_break=(stage, 3), legs_visible=False), program=None, act=act)
    assert (L.WOBBLED in " ".join(said)) == chair == ("turn" not in out) == session.wobbly


def test_last_time_was_wobbly_so_the_chair_is_recommended(tmp_path):
    r = {"method": "upper_body", "confidence": "medium", "why": "", "stances": 3}
    R.save("P01", {"balance": {**r, "passed": 1, "holds": [10.0, 3.0]}}, tmp_path)
    assert R.wobbly_last_time("P01", tmp_path)
    R.save("P01", {"balance": {**r, "passed": 3, "holds": [10.0] * 3}}, tmp_path)
    assert not R.wobbly_last_time("P01", tmp_path) and R.next_day("P01", tmp_path)
    R.save("P01", {"balance": None}, tmp_path, events=["stumble", "dizzy"], about="Everyday session")
    assert R.wobbly_last_time("P01", tmp_path) and R.next_day("P01", tmp_path) is None
    person, session, keys = SimPerson(), Session(program=None, helper=False, wobbly=True), [SPACE]
    said = []
    while session.step.name != "support" or session.step.phase != "running":
        said += session.update(person.read(session), False, keys)
        keys = []
    assert L.SUPPORT_WOBBLY in said and L.SUPPORT not in said


def test_a_check_up_leaves_out_what_would_be_too_much():
    _, said, out, _ = go(SimPerson(balance_break=(1, 3), stand_period=9.0, legs_visible=False), program="checkup")
    assert out["chair_stand"]["count"] < C.FIVE_MIN_STANDS and not {"five_stand", "turn", "reach"} & set(out) and out["step_test"]
    assert L.LEFT_FIVE in " ".join(said) and L.LEFT_TURN in " ".join(said) and said.index(L.STOP_IF) < said.index(L.ARMS)
    assert out["balance"]["discuss"] and L.SHOW_DOCTOR in " ".join(said)


def test_no_stands_at_all_is_worth_a_doctor():
    class Tired(SimPerson):
        def _chair(self, tau):
            return 0.0
    _, said, out, _ = go(Tired(legs_visible=False), ["chair_stand"])
    assert out["chair_stand"]["count"] == 0 and out["chair_stand"]["discuss"] and L.SHOW_DOCTOR in " ".join(said)


def test_the_message_is_in_the_words_of_whoever_sends_it():
    _, _, out, _ = go(SimPerson(balance_break=(1, 3.6), legs_visible=False), ["balance", "back_step"])
    day = datetime(2026, 12, 30)               # always the same: OpenCV can't read about one code in seven that a phone can
    s = R.summary(out, events=["stumble"], today=day)
    text = send.message(s, R.rows(out), day, L.my_day(False, True, True, False), ["stumble"])
    lines = text.splitlines()
    assert lines[:3] == ["I did my Renou exercises today, holding my chair, on my own.", L.ME["stumble"], "I tried both, and finished one."]
    assert any(line.startswith("Balance: 1 of 3 (Half step: 3") for line in lines) and "Steps back: about 10 of 10" in lines
    assert lines.index("For a physiotherapist, 30 December 2026:") > 3 and not {"You", "you", "your"} & set(text.replace(".", " ").split())
    assert decoded(text).startswith("mailto:")


def decoded(text):
    big = np.array([[0 if v == "1" else 255 for v in row] for row in send.square(text)], np.uint8)
    big = cv2.copyMakeBorder(cv2.resize(big, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST), 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    return cv2.QRCodeDetector().detectAndDecode(big)[0]


def test_theres_time_for_the_room_to_stop_between_the_turns():
    times = {}

    def act(session, t):
        if session.step.name == "turn":
            times.setdefault((len(session.step.times), session.step.sub), session.t)
        return []
    go(SimPerson(legs_visible=False), ["turn"], act=act)
    assert times[1, "tell"] - times[1, "rest"] >= C.TURN_REST_S


# ---- after round five: where one rule met another
def in_a_rest(hold):
    person = SimPerson(legs_visible=False)
    act = lambda s, t: [SPACE if hold else MORE] if s.step.name == "support" and s.step.phase == "running" else []        # noqa: E731
    session, _, _, _ = go(person, program=None, act=act, until=lambda s: s.step.name == "rest" and s.can_switch and s.step.t0 is not None)
    return person, session


def test_no_thanks_never_takes_the_chair_away():
    person, session = in_a_rest(hold=True)
    now = commands(session, False)
    assert not {"no", "no thanks", "no thank you", "yes", "okay"} & set(now) and now["without it"][1] == now["without the chair"][1] == FREE
    press(session, person, SKIP)                                     # and no button does either
    assert session.cal.hold and session.step.name == "rest" and not session.paused
    assert press(session, person, FREE) == [L.LET_GO] and session.cal.hold
    s = state(person.read(session), session, SimVoice())
    assert s["button"] == ["With my chair", "space"] and s["small"][0] == ["Without it", "more"] and "yes" not in s["caption"]
    press(session, person, SPACE)
    assert session.cal.hold and session.step.name == "rest" and not session.paused
    press(session, person, FREE), press(session, person, MORE)
    assert not session.cal.hold and "turn" in [c.name for c in session.plan]


def test_keeping_the_chair_is_what_silence_means():
    person, session = in_a_rest(hold=True)
    press(session, person, FREE)
    for _ in range(int(30 * (C.LET_GO_S + 2))):
        session.update(person.read(session))
    assert session.cal.hold and not session.paused


def test_okay_in_a_rest_isnt_asking_for_the_chair():
    person, session = in_a_rest(hold=False)
    now = commands(session, False)
    assert not {"yes", "okay", "sure"} & set(now) and now["with my chair"] == ["With my chair", "skip"]


@pytest.mark.parametrize("after, how", [("fine", None), ("no", "chest"), ("quiet", "up")])
def test_out_of_breath_is_what_marching_does(after, how):
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise", "side_step"], until=lambda s: s.step.name == "heel_raise" and s.step.phase == "running" and s.step.reps() == 3)
    assert commands(session, False)["i'm out of breath"][1] == BREATH
    assert press(session, person, BREATH) == [L.BREATH] and session.paused == "key"
    said = []
    while session.paused == "key":
        said += session.update(person.read(session))
    assert said[-1] == L.BREATH_BACK and commands(session, False)["yes"][1] == SPACE
    for _ in range(30):
        session.update(person.read(session))
    if after == "quiet":
        while session.paused == "check":
            session.update(person.read(session))
    else:
        press(session, person, SPACE if after == "fine" else MORE)
    assert session.paused == ("key" if how is None else "help") and (how is None or session.check["how"] == how)
    assert session.events == (["chest"] if after == "no" else [])


def test_out_of_breath_after_the_march_means_thats_enough():
    act = lambda s, t: [BREATH] if s.step.phase == "ask" and t > 5 else []        # noqa: E731
    _, said, out, _ = go(SimPerson(legs_visible=False), ["step_test"], act=act)
    assert L.STEPS_ENOUGH in said and L.BREATH not in said and "more_steps" not in out["step_test"] and L.STOP_HERE not in said


def test_what_hurt_isnt_the_homework():
    _, said, out, _ = reported(HURTS, name="heel_raise", names=["heel_raise", "side_step"])
    assert L.PRACTISE_LEAD not in " ".join(said)
    r = {"count": 3, "goal": 10, "unfinished": True, "confidence": "high", "method": "upper_body"}
    assert R.practise({"heel_raise": r}) == L.PRACTISE["heel_raise"] and R.practise({"heel_raise": r}, {"heel_raise"}) == ""


def test_it_hurts_isnt_an_emergency():
    person = SimPerson(scare=("heel_raise", 6.0, "stumble"), legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise", "side_step"], until=lambda s: s.paused == "check")
    said = press(session, person, HURTS)
    assert said == [L.HURTS_TOO] and session.paused == "check" and state(person.read(session), session, SimVoice())["also"] == f"{L.SIT_NOW} We'll leave that one."


def test_a_second_go_with_the_chair_isnt_standing_free():
    act = lambda s, t: [MORE] if s.step.name == "support" and s.step.phase == "running" else say_yes(s, t)        # noqa: E731
    session, said, out, _ = go(SimPerson(balance_break=(0, 4), steadies=True, legs_visible=False), program=None, act=act)
    r = out["balance"]
    assert r["passed"] == 3 and r["chair_used"] and "with the chair" in dict((row[0], row[2]) for row in R.rows(out))["Balance"]
    assert L.WOBBLED in " ".join(said) and "turn" not in out and session.wobbly


def test_back_from_the_door():
    person = SimPerson(scare=("heel_raise", 6.0, "gone"), legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.paused == "help")
    said = []
    for _ in range(int(30 * C.HELP_AGAIN_S * (C.HELP_TIMES + 3))):
        said += session.update(person.read(session))
    assert said.count(L.HELP[L.ALONE]) == C.HELP_TIMES - 1 and session.paused == "help"            # not for ever
    person.scare = person.scared = None
    while session.paused == "help":
        said += session.update(person.read(session))
    assert said[-1] == L.THERE_YOU_ARE and session.paused == "check"


def test_asking_for_help_isnt_undone_by_standing_there():
    person = SimPerson(legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=running("heel_raise"))
    press(session, person, HELP)
    for _ in range(600):
        session.update(person.read(session))
    assert session.paused == "help"


@pytest.mark.parametrize("told", [True, False])
def test_the_doctor_isnt_forgotten(told):
    person, session = SimPerson(legs_visible=False), Session(["arm_raise"], program=None, helper=False, unwell="dizzy")
    s = state(person.read(session), session, SimVoice())
    assert L.DOCTOR_ASK["dizzy"] in s["hint"]
    session.update(person.read(session), False, [SPACE])
    for _ in range(40):
        session.update(person.read(session))
    s = state(person.read(session), session, SimVoice())
    assert s["scene"] == "who" and s["cards"] == ("I've told them", "Not yet") and commands(session, False)["yes"][1] == SPACE
    press(session, person, SPACE if told else MORE)
    while session.step.name == "doctor":
        session.update(person.read(session))
    assert session.step.name == ("support" if told else "idle") and session.unwell == (None if told else "dizzy")
    if told:
        said = []
        while session.step.name != "support" or session.step.phase != "running":
            said += session.update(person.read(session))
        assert L.SUPPORT_WOBBLY in said


def test_less_than_last_time_is_said_kindly_and_twice_is_for_a_doctor():
    r = {"chair_stand": {"count": 9, "method": "upper_body", "confidence": "high", "why": "", "discuss": False}}
    last = {"chair_stand": {"upper_body": {"count": 14}}}
    assert R.summary(r, last)["better"] == L.FEWER["chair_stand"] and R.summary(r, last, away=True)["better"] == L.AFTER_A_BREAK
    assert R.summary(r, {"chair_stand": {"upper_body": {"count": 10}}})["better"] == ""             # one fewer is nothing
    assert R.lower_twice("chair_stand", r["chair_stand"], {"chair_stand": {"upper_body": [14, 11]}})
    assert not R.lower_twice("chair_stand", r["chair_stand"], {"chair_stand": {"upper_body": [11, 14]}})
    assert R.summary(r, count=20)["better"] == "That's twenty sessions now." and R.summary(r, count=21)["better"] == ""


def test_welcome_back():
    from datetime import date, timedelta
    for days, back in ((3, False), (30, True)):
        person, session, said = SimPerson(), Session(["arm_raise"], last_day=date.today() - timedelta(days=days)), []
        said += session.update(person.read(session), False, [SPACE])
        while session.step.name != "who" or session.step.phase != "running":
            said += session.update(person.read(session))
        assert (L.WHO_BACK in said) == back


def test_what_only_the_first_times_need():
    for count, first, new in ((0, True, True), (2, False, True), (3, False, False)):
        person, voice, keys = SimPerson(legs_visible=False), SimVoice(), [SPACE]
        session = Session(["heel_raise"], helper=False, program="confident", count=count)
        while not session.sessions_done:
            frame = person.read(session)
            voice.now = frame.t
            speak(voice, session, session.update(frame, voice.speaking, keys))
            keys = []
        said = [text for _, text in voice.said]
        assert (L.DOCTOR_FIRST in said) == first and session.count == count + 1
        for line in (L.FIRST_TIME, L.STAND_NEW, L.fill(L.HEELS_DONE_NEW, C.REPS)):
            assert (line in said) == new
        assert L.STOP_IF in said


def test_plus_at_the_clock_may_be_someone_who_needs_help():
    person, session = SimPerson(), Session(count=7)
    session.update(person.read(session))
    assert press(session, person, MORE) == [L.PLUS_AT_CLOCK] and session.step.name == "idle"
    assert L.PLUS_AT_CLOCK_NOW in state(person.read(session), session, SimVoice())["hint"]
    press(session, person, MORE)
    assert session.step.name == "where"
    session = Session(count=7)
    press(session, person, MORE)
    for _ in range(int(30 * (C.PLUS_AGAIN_S + 1))):
        session.update(person.read(session))
    assert press(session, person, MORE) == [L.PLUS_AT_CLOCK]


def test_renou_hears_them_say_stop_when_its_set_up():
    person, voice, session, keys = SimPerson(legs_visible=False), SimVoice(), Session(program=None), [MORE]
    while not session.setups_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = [SPACE] if session.step.name == "where" and session.step.phase == "running" and not voice.speaking else []
        if session.step.name == "fit_voice" and session.step.phase == "running" and not voice.speaking:
            assert commands(session, False)["stop"] == ["Stop", "heard"]
            keys = ["heard"]
    said = [text for _, text in voice.said]
    assert L.VOICE_HEARD in said and L.TRY_VOICE_AGAIN not in said


def test_getting_up_is_an_answer_to_is_standing_hard():
    person = SimPerson(cant_stand=True, legs_visible=False)
    session, _, _, _ = go(person, ["heel_raise"], until=lambda s: s.step.name == "seated" and s.step.phase == "running")
    person.cant_stand = False
    person.stood = True
    kp = SimPerson(legs_visible=False)
    for _ in range(90):
        frame = person.read(session)
        frame.kp = kp._hide(kp._front(0.0, 0.0))
        session.update(frame)
        if session.step.name != "seated":
            break
    assert session.step.name == "stand" and not session.cal.stay_seated
