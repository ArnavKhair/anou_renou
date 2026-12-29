"""After a good minute of marching, Renou asks if they'd like another. No answer means no."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import lines as L  # noqa: E402
import results as R  # noqa: E402
from app import END, SKIP, SPACE, Session, speak  # noqa: E402
from screen import commands, state  # noqa: E402
from sim import SimPerson, SimVoice  # noqa: E402


def march(act=lambda step, t: [], person=None, name="step_test"):
    """One march. `act(step, seconds in this phase)` gives the keys to press."""
    person, voice, out = person or SimPerson(legs_visible=False), SimVoice(), []
    session = Session([name], on_results=out.append, helper=False, program="supported" if name == "short_march" else "confident")
    keys, was, since, phases = [SPACE], None, 0.0, []
    while not session.sessions_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        state(frame, session, voice)               # every moment can be shown
        now = session.step.name, session.step.phase, session.paused
        if now != was:
            was, since = now, frame.t
            phases.append(now)
        keys = act(session.step, frame.t - since) if session.step.name == name else []
        assert frame.t < 600, now
    return out[0][name], [text for _, text in voice.said], phases


def answer(key, after=4.0):
    return lambda step, t: [key] if step.phase == "ask" and t >= after else []


def test_no_answer_means_no():
    r, said, phases = march()
    assert L.STEPS_ASK in said and L.STEPS_ENOUGH in said and L.STEPS_MORE not in said
    assert r["steps"] >= C.STEP_MORE_MIN and "more_steps" not in r
    assert [p for name, p, _ in phases if name == "step_test"].count("running") == 1


def test_saying_no():
    r, said, _ = march(answer(SKIP))
    assert L.STEPS_ENOUGH in said and L.STEPS_MORE not in said and "more_steps" not in r


@pytest.mark.parametrize("legs", [True, False])
@pytest.mark.parametrize("after", [1.0, 9.0])                    # talking over the question is fine
def test_another_minute(after, legs):
    r, said, _ = march(answer(SPACE, after), SimPerson(legs_visible=legs))
    assert L.STEPS_ENOUGH not in said and said.count(L.GO) == 1 + 1
    assert abs(r["steps"] - 48) <= 2 and abs(r["more_steps"] - 48) <= 2 and r["more_seconds"] == C.STEP_S
    assert R.rows({"step_test": r})[0][2] == f"and {r['more_steps']} in one more minute"
    once = march(person=SimPerson(legs_visible=legs))[0]
    assert R.kind(r) == R.kind(once) and r["confidence"] == once["confidence"]     # still compared on the first minute


def test_few_steps_and_it_just_ends():
    r, said, _ = march(person=SimPerson(legs_visible=False, step_rate=0.4))
    assert 0 < r["steps"] < C.STEP_MORE_MIN and L.STEPS_ASK not in said


def test_the_easy_march_never_asks():
    assert L.STEPS_ASK not in march(name="short_march")[1]


@pytest.mark.parametrize("key", [SKIP, END])
def test_stopping_in_the_second_minute_keeps_the_first(key):
    def act(step, t):
        return [SPACE] if step.phase == "ask" and t > 4 else [key] if step.banked and step.phase == "running" and t > 20 else []
    r, _, _ = march(act)
    assert abs(r["steps"] - 48) <= 2 and "more_steps" not in r


def test_pausing_the_second_minute_only_repeats_that():
    done = []

    def act(step, t):
        if step.phase == "ask" and t > 4:
            return [SPACE]
        if step.banked and step.phase == "running" and t > 20 and len(done) < 2:       # pause, then carry on
            done.append(t)
            return [SPACE]
        return []
    r, said, _ = march(act)
    assert len(done) == 2 and said.count(L.STEPS["alone"]) == 1
    assert abs(r["steps"] - 48) <= 2 and abs(r["more_steps"] - 48) <= 2


def test_covering_the_camera_asks_again():
    class Covers(SimPerson):
        until = None

        def _covered(self, session):
            if session.step.name == "step_test" and session.step.phase == "ask" and self.until is None:
                self.until = self.t + 9, self.t + 6
            return super()._covered(session) or bool(self.until and self.until[1] < self.t < self.until[0])
    r, said, phases = march(person=Covers(legs_visible=False))
    assert ("step_test", "ask", "covered") in phases and said.count(L.STEPS_ASK) == 2
    assert "more_steps" not in r


def test_a_press_as_the_minute_ends_isnt_an_answer():
    _, said, _ = march(lambda step, t: [SPACE] if step.phase == "ask" and t < 0.5 else [])
    assert L.STEPS_MORE not in said


def test_what_can_be_said():
    person, session, keys = SimPerson(), Session(["step_test"], helper=False), [SPACE]
    while session.step.phase != "ask":
        session.update(person.read(session), False, keys)
        keys = []
    seen = commands(session, False)
    assert seen["yes"] == seen["keep going"] == ["Keep going", "space"]
    assert seen["no"] == seen["that's enough"] == ["That's enough", "skip"] and "pause" not in seen
    assert not any(phrase in L.STEPS_ASK.lower() for phrase in ("keep going", "another minute", "that's enough"))      # or it'd hear itself
