"""`--no-chair`, for testing: a whole session standing up, with nothing said about a chair."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import exercises  # noqa: E402
import lines as L  # noqa: E402
from app import Recorder, Session, main, replay, run_sim  # noqa: E402
from sim import SimPair, SimPerson  # noqa: E402

CHAIR = re.compile(r"\b(chair|seat|sit|sitting|hold on)\b", re.I)


@pytest.mark.parametrize("helper", [True, False])
def test_the_whole_session_without_a_chair(helper):
    person = SimPerson(legs_visible=False)
    session, voice, out = run_sim(person, program="no_chair", helper=helper)
    assert list(out) == C.NO_CHAIR and all(out.values())
    assert [out[n]["count"] for n in ("heel_raise", "side_step", "back_step")] == [10, 10, 10]
    assert out["balance"]["holds"] == [10.0] * 3
    assert None not in (out["turn"]["left"], out["turn"]["right"], out["reach"]["torsos"])
    assert not any(r.get("held") for r in out.values())
    said = [text for _, text in voice.said]
    assert L.STAND_FIRST in said and L.MOVE_ON not in said
    parts = {part for text in said for part in L.split(text)}
    # When to stop is the same for everyone, and there's always somewhere to sit
    assert not [p for p in parts if CHAIR.search(p) and p not in L.STOP_IF]
    assert not {p for p in parts if not any(c.isdigit() for c in p)} - set(L.fixed())      # all recorded ahead
    assert max(map(len, parts)) < 100


def test_only_one_step_of_set_up_and_no_question_about_the_chair():
    steps = [s.name for s in Session(program="no_chair").plan]
    assert steps[:5] == ["idle", "uncover", "who", "meet", "face"]
    assert not {"support", "sit", "stand"} & set(steps)
    assert all(s.name in ("who", "support", "sit", "stand") or s.name in steps for s in Session(program="confident").plan
               if s.name not in exercises.ALL)


def test_the_answer_to_just_me_doesnt_mention_a_chair():
    from app import SPACE
    from sim import SimVoice
    for program, clear in (("no_chair", True), ("checkup", False)):
        person, voice, session, said = SimPerson(), SimVoice(), Session(program=program), []
        keys = [SPACE]
        while session.step.name in ("idle", "uncover", "who"):
            frame = person.read(session)
            voice.now = frame.t
            for line in session.update(frame, voice.speaking, keys):
                voice.say(line)
                said.append(line)
            keys = [SPACE] if session.step.name == "who" and session.step.phase == "running" and not voice.speaking else []
        assert (L.WHO_ALONE[L.NO_CHAIR] in said) == clear and (L.WHO_ALONE[L.ALONE] in said) != clear


def test_a_helper_can_be_followed():
    _, _, out = run_sim(SimPair(legs_visible=False), ["heel_raise", "side_step"], program="no_chair")
    assert [out[n]["count"] for n in ("heel_raise", "side_step")] == [10, 10]


def test_a_recording_replays(tmp_path):
    path, names = tmp_path / "s.jsonl", ["arm_raise", "heel_raise"]
    recorder = Recorder(path, helper=False, program="no_chair")
    _, _, out = run_sim(SimPerson(legs_visible=False), names, recorder=recorder, helper=False, program="no_chair")
    recorder.close()
    assert replay(path, names) == [out]


@pytest.mark.parametrize("name", ["chair_stand", "five_stand", "easy_stand", "tug", "short_march"])
def test_exercises_with_a_chair_are_turned_away(name):
    with pytest.raises(SystemExit, match=name):
        Session([name], program="no_chair")


@pytest.mark.parametrize("also", [["--checkup"], ["--space", "large"]])
def test_it_is_a_session_of_its_own(also, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["app.py", "--sim", "--no-chair", *also])
    with pytest.raises(SystemExit):
        main()
