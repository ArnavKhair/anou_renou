"""The two everyday sessions, and the exercises only they have. With the simulated person, so this shows the rules work as
written, not that they match real people."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import lines as L  # noqa: E402
import pose as P  # noqa: E402
import results as R  # noqa: E402
from app import MORE, SPACE, Recorder, Session, replay, run_sim, speak  # noqa: E402
from exercises.reps import ThereAndBack  # noqa: E402
from sim import SimPair, SimPerson, SimVoice  # noqa: E402

REPS = ["heel_raise", "side_step", "back_step"]


@pytest.mark.parametrize("legs", [False, True])
@pytest.mark.parametrize("program", ["supported", "confident"])
@pytest.mark.parametrize("helper", [True, False])
def test_the_whole_session(program, helper, legs):
    person = SimPerson(legs_visible=legs)
    session, voice, out = run_sim(person, program=program, helper=helper)
    assert list(out) == C.SESSIONS[program] and all(out.values())
    held = program == "supported"
    for name in ("heel_raise", "side_step"):
        assert out[name]["count"] == out[name]["goal"] == C.REPS and out[name].get("held", False) == held
    assert out["side_step"]["right"] == out["side_step"]["left"] == 5
    assert out["balance"]["holds"] == [10.0] * 3                 # one leg is only for the check-up
    if held:
        assert out["easy_stand"]["count"] == C.EASY_STANDS 
        assert abs(out["short_march"]["steps"] - person.truth["swings"]) <= 2
    assert abs(voice.now / 60 - C.MINUTES[program]) < 1             # what they were told before choosing
    said = " ".join(text for _, text in voice.said)
    assert (L.fill(L.SIDE_SWAP, C.REPS) in said) == held and L.MOVE_ON not in said and L.REPS_STOPPED not in said


@pytest.mark.parametrize("hold", [True, False])
@pytest.mark.parametrize("period", [1.3, 2.5, 5.0])
@pytest.mark.parametrize("name", REPS)
def test_every_one_is_counted_once(name, period, hold):
    if hold and name == "back_step":
        pytest.skip("only in the session without holding on")
    seen = []

    class Watched(SimPerson):
        def _rep(self, step):
            super()._rep(step)
            seen.append((max(self.up, abs(self.across) / 4, self.smaller), step.reps()))
    _, _, out = run_sim(Watched(rep_period=period, legs_visible=False), [name], program="supported" if hold else "confident")
    assert out[name]["count"] == 10
    moves = sum(a[0] <= 0.004 < b[0] for a, b in zip(seen, seen[1:]))
    assert moves == 10, moves                      # neither one counted twice nor one missed


@pytest.mark.parametrize("name, how", [("heel_raise", {"heel": 0.03}), ("heel_raise", {"heel": -0.12}),
                                       ("side_step", {"side": 0.12}), ("back_step", {"back": 0.015}), ("back_step", {"back": -0.09})])
def test_small_or_wrong_moves_dont_count(name, how):
    """Swaying, bending the knees or coming nearer. Then it moves on, without a fuss."""
    _, voice, out = run_sim(SimPerson(legs_visible=False, **how), [name], program="confident")
    assert out[name]["count"] == 0
    assert L.MOVE_ON in [text for _, text in voice.said]


def test_lifting_the_arms_is_not_a_heel_raise():
    class Waves(SimPerson):
        def _rep(self, step):
            self.arm = (90 + 80 * np.sin(self.t), 90 - 80 * np.sin(self.t))
    _, _, out = run_sim(Waves(legs_visible=False), ["heel_raise"], program="confident")
    assert out["heel_raise"]["count"] == 0


@pytest.mark.parametrize("name", ["heel_raise", "side_step"])
def test_stopping_early_keeps_what_was_done(name):
    _, voice, out = run_sim(SimPerson(legs_visible=False, gives_up_after=4), [name], program="supported")
    assert out[name]["count"] == 4 and L.REPS_STOPPED in [text for _, text in voice.said]
    assert R.rows(out)[0][1] == "4 of 10"


def test_moving_to_a_new_spot_is_not_a_step():
    """Shuffling along and staying there: that's where the next step starts from."""
    c, t, got = ThereAndBack(C.SIDE_OUT, C.STEP_STILL), 0.0, []
    for target, seconds in ((0, 2), (0.5, 6), (1.0, 1), (0.5, 2)):
        for _ in range(int(seconds * 30)):
            t += 1 / 30
            got.append(c.update(t, target))
    assert [g for g in got if g] == [1]


def test_with_a_helper_beside_them():
    person = SimPair(legs_visible=False)
    session, voice, out = run_sim(person, ["heel_raise", "side_step"], program="supported")
    assert [out[n]["count"] for n in ("heel_raise", "side_step")] == [10, 10]
    assert not any(r.get("assisted") for r in out.values())


def test_holding_on_is_only_compared_with_holding_on():
    free = {"passed": 3, "stances": 3, "method": "upper_body"}
    assert R.kind({**free, "held": True}) != R.kind(free)
    _, _, out = run_sim(SimPerson(balance_break=(1, 4.0), legs_visible=False), ["balance"], program="supported")
    assert out["balance"]["passed"] == 1 and out["balance"]["held"] and not out["balance"]["discuss"]


@pytest.mark.parametrize("answer, program", [(SPACE, "supported"), (MORE, "confident")])
def test_a_recording_remembers_the_answer(answer, program, tmp_path):
    """The answers are only key presses, so a replay has to end up in the same session by itself."""
    names = ["heel_raise", "side_step"]
    out, path = [], tmp_path / "s.jsonl"
    person, voice, keys = SimPerson(legs_visible=False), SimVoice(), [SPACE]
    session, recorder = Session(names, on_results=out.append, program=None), Recorder(path, program=None)
    while not session.sessions_done:
        frame = person.read(session)
        voice.now = frame.t
        recorder.write(frame, voice.speaking, keys)
        speak(voice, session, session.update(frame, voice.speaking, keys))
        asked = session.step.name in ("who", "support") and session.step.phase == "running" and not voice.speaking
        keys = [answer] if asked else []
    recorder.close()
    assert out[0]["heel_raise"].get("held", False) == (program == "supported")
    assert replay(path, names) == out


def test_the_words_match_whether_theyre_holding_on():
    """What Renou says, for each of the four ways someone can be there."""
    said = {}
    for program in C.SESSIONS:
        for helper in (True, False):
            _, voice, _ = run_sim(SimPerson(legs_visible=False), program=program, helper=helper)
            said[program, helper] = " ".join(text for _, text in voice.said)
    for helper in (True, False):
        held, free = said["supported", helper], said["confident", helper]
        for words in (L.BALANCE, L.HEELS, L.SIDE):
            assert L.fill(words[L.HOLDING], C.REPS) in held and L.fill(words[L.HOLDING], C.REPS) not in free
        assert L.ARMS_SEATED in held and L.ARMS in free and L.fill(L.HEELS[L.FREE], C.REPS) in free and L.fill(L.SIDE[L.FREE], C.REPS) in free
        assert L.BALANCE[L.ALONE] in free and L.fill(L.BACK[L.HELPER if helper else L.ALONE], C.REPS) in free
    assert "And hold." in L.fixed()


def test_every_exercise_has_its_words():
    import exercises
    coach = (Path(__file__).resolve().parents[1] / "web" / "figure.js").read_text()
    for name in exercises.ALL:
        assert name in R.LABELS and name in L.NEXT and f'case "{name}"' in coach, name
