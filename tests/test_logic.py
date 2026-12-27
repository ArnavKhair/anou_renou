"""Logic tests with the simulated person. They show the rules work as written, not that
they match real people."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import results as R  # noqa: E402
from app import Recorder, Session, replay, run_sim  # noqa: E402
from sim import SimPerson  # noqa: E402


def test_full_session_large_space():
    person = SimPerson()
    session, voice, out = run_sim(person, space="large")
    assert list(out) == C.EXERCISES["large"]
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]
    assert abs(out["tug"]["seconds"] - person.truth["tug"]) <= 0.5
    assert out["balance"]["passed"] == 4
    assert out["step_test"]["steps"] == person.truth["step_test"]
    said = " ".join(text for _, text in voice.said)
    assert said.index("uncover the camera") < said.index("Please sit") < said.index("cover the camera. Thank")
    assert session.step.name == "idle"


def test_chair_stand_three_speeds():
    for period in (1.5, 2.6, 4.2):
        person = SimPerson(stand_period=period)
        _, _, out = run_sim(person, ["chair_stand"])
        assert out["chair_stand"]["count"] == person.truth["chair_stand"], period


def test_tug_time():
    for seconds in (8.0, 11.0, 17.5):
        _, _, out = run_sim(SimPerson(tug_seconds=seconds, legs_visible=False), ["tug"], space="large")
        assert abs(out["tug"]["seconds"] - seconds) <= 0.5
        assert out["tug"]["discuss"] == (seconds >= 12)


def test_balance_pass():
    _, _, out = run_sim(SimPerson(), ["balance"])
    assert out["balance"]["holds"] == [10.0] * 4
    assert (out["balance"]["passed"], out["balance"]["discuss"]) == (4, False)


@pytest.mark.parametrize("stage, after", [(2, 6.0), (3, 4.0)])
def test_balance_break_caught(stage, after):
    _, _, out = run_sim(SimPerson(balance_break=(stage, after)), ["balance"])
    assert out["balance"]["passed"] == stage == len(out["balance"]["holds"]) - 1
    assert abs(out["balance"]["holds"][-1] - after) <= 1.0
    assert out["balance"]["discuss"] == (stage < 3)


def test_steps_two_speeds():
    for rate in (0.6, 1.1):
        person = SimPerson(step_rate=rate)
        _, _, out = run_sim(person, ["step_test"])
        assert out["step_test"]["steps"] == person.truth["step_test"] > 0


def test_low_knee_lifts_not_counted():
    _, _, out = run_sim(SimPerson(knee_lift=0.35), ["step_test"])
    assert out["step_test"]["steps"] == 0


def test_dual_task():
    _, _, out = run_sim(SimPerson(step_rate=1.0, count_slowdown=0.8), ["dual_task"])
    assert out["dual_task"]["steps_per_min"] == pytest.approx(60, abs=2)
    assert out["dual_task"]["change_percent"] == pytest.approx(-20, abs=4)


def test_cover_pauses_and_restarts():
    person = SimPerson(cover_at=("chair_stand", 10.0, 4.0))
    _, voice, out = run_sim(person, ["chair_stand"])
    assert sum(text.startswith("Chair stands.") for _, text in voice.said) == 2
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]      # a full, fresh 30 s


@pytest.mark.parametrize("space", ["small", "large"])
def test_record_replay_match(tmp_path, space):
    path = tmp_path / "run.jsonl"
    rec = Recorder(path, space, 165)
    _, _, out = run_sim(SimPerson(legs_visible=False), recorder=rec, space=space, height_cm=165)
    rec.close()
    assert replay(path) == [out]


def test_keys_pause_skip_and_end():
    """Space pauses, s skips, Esc goes to results; skipping calibration skips its exercises."""
    person, session = SimPerson(), Session(space="large")

    def go(until, key=None):
        session.update(person.read(session), False, [key] if key else [])
        for _ in range(3000):
            if until():
                return
            session.update(person.read(session))
        raise AssertionError(session.step.name)

    go(lambda: session.step.name == "sit", "space")
    go(lambda: session.paused == "key", "space")
    go(lambda: session.paused is None, "space")
    go(lambda: session.step.name == "face", "skip")       # no seat height: sit -> stand -> both chair exercises
    assert session.results == {"chair_stand": None, "tug": None}
    go(lambda: session.step.name == "balance")
    go(lambda: session.step.name == "results", "end")
    assert [r[1] for r in session.rows] == ["skipped"] * 3


# ---- Small space: shoulders and hips only --------------------------------

def test_full_session_small_space_without_legs():
    person = SimPerson(legs_visible=False)
    _, voice, out = run_sim(person, space="small", height_cm=165)
    assert list(out) == C.EXERCISES["small"]
    assert all(r["method"] == "upper_body" for r in out.values())
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]
    assert out["balance"]["passed"] == 4
    assert out["step_test"]["confidence"] == "low"
    assert abs(out["step_test"]["steps"] - person.truth["swings"]) <= 2
    said = " ".join(text for _, text in voice.said).lower()
    assert "can't see" not in said and "both of your feet" not in said
    assert "about" in R.rows({"step_test": out["step_test"]})[0][1]


def test_legs_in_view_add_confidence_not_different_counts():
    (_, _, without), (_, _, with_legs) = (run_sim(SimPerson(legs_visible=v), space="small") for v in (False, True))
    for name in ("chair_stand", "balance", "reach", "step_test", "five_stand"):
        assert with_legs[name]["method"] == "full_body", name
    levels = ["low", "medium", "high"]
    for name in with_legs:
        assert levels.index(with_legs[name]["confidence"]) >= levels.index(without[name]["confidence"]), name
    assert with_legs["step_test"]["confidence"] == "high"
    assert with_legs["chair_stand"]["count"] == without["chair_stand"]["count"]
    assert with_legs["balance"]["holds"] == without["balance"]["holds"]
    assert abs(with_legs["step_test"]["steps"] - without["step_test"]["steps"]) <= 2


def test_five_stand_time():
    for period in (1.6, 2.5, 4.0):
        person = SimPerson(stand_period=period, legs_visible=False)
        _, _, out = run_sim(person, ["five_stand"])
        assert abs(out["five_stand"]["seconds"] - person.truth["five_stand"]) <= 0.3
        assert out["five_stand"]["discuss"] == (period == 4.0)


def test_arm_raise_angles():
    _, _, out = run_sim(SimPerson(arms=(170, 120), legs_visible=False), ["arm_raise"])
    assert out["arm_raise"]["left"] == pytest.approx(170, abs=4)
    assert out["arm_raise"]["right"] == pytest.approx(120, abs=4)


def test_turn_times():
    _, _, out = run_sim(SimPerson(turn_seconds=(3.5, 7.0), legs_visible=False), ["turn"])
    assert out["turn"]["right"] == pytest.approx(3.5, abs=0.4)
    assert out["turn"]["left"] == pytest.approx(7.0, abs=0.5)


def test_turn_not_guessed_when_back_looks_like_front():
    _, _, out = run_sim(SimPerson(back_mistaken=True, legs_visible=False), ["turn"])
    assert (out["turn"]["right"], out["turn"]["left"]) == (None, None)


def test_reach():
    _, _, out = run_sim(SimPerson(reach=0.6, legs_visible=False), ["reach"], height_cm=170)
    assert out["reach"]["torsos"] == pytest.approx(0.6, abs=0.04)
    assert out["reach"]["cm"] == pytest.approx(0.6 * 0.288 * 170, abs=2)
    assert not out["reach"]["discuss"]
    _, _, out = run_sim(SimPerson(reach=0.2, legs_visible=False), ["reach"], height_cm=170)
    assert out["reach"]["discuss"]
    _, _, out = run_sim(SimPerson(reach=0.2, legs_visible=False), ["reach"])
    assert out["reach"]["cm"] is None and not out["reach"]["discuss"]       # no height, no cut-off


def test_reach_step_is_redone():
    _, voice, out = run_sim(SimPerson(step_on_first_reach=True, legs_visible=False), ["reach"])
    assert sum("may have been a step" in text for _, text in voice.said) == 1
    assert len(out["reach"]["tries"]) == 3 and None not in out["reach"]["tries"]


def test_balance_without_feet():
    _, _, out = run_sim(SimPerson(balance_break=(1, 5.0), legs_visible=False), ["balance"])
    assert out["balance"]["holds"][0] == 10.0
    assert abs(out["balance"]["holds"][1] - 5.0) <= 1.0


def test_helper_key_ends_the_hold():
    person, session, done = SimPerson(legs_visible=False), None, []
    session = Session(["balance"], on_results=done.append)
    keys = ["space"]
    while not done:
        frame = person.read(session)
        session.update(frame, False, keys)
        step = session.step
        pressed = step.name == "balance" and step.sub == "hold" and frame.t - step.hold_t0 > 3
        keys = ["foot"] if pressed else []
    assert len(done[0]["balance"]["holds"]) == 1
    assert done[0]["balance"]["holds"][0] == pytest.approx(3.0, abs=0.2)


def test_standing_still_is_not_marching():
    person = SimPerson(step_rate=0.0, knee_lift=0.0, legs_visible=False)
    _, _, out = run_sim(person, ["step_test"])
    assert out["step_test"]["steps"] == 0


class Jittery(SimPerson):
    """A poor camera picture, plus the small sway everyone has when standing."""
    def read(self, session):
        frame = super().read(session)
        if frame.kp is not None:
            frame.kp[:, 0] += 0.02 * 0.2 * math.sin(2 * math.pi * 0.4 * frame.t)
        return frame


@pytest.mark.parametrize("noise", [0.003, 0.006])
def test_jittery_camera(noise):
    person = Jittery(noise=noise, legs_visible=False)
    _, _, out = run_sim(person)
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]
    assert out["balance"]["holds"] == [10.0] * 4
    assert abs(out["step_test"]["steps"] - person.truth["swings"]) <= 5
    _, _, out = run_sim(Jittery(noise=noise, step_rate=0.0, knee_lift=0.0, legs_visible=False), ["step_test"])
    # Standing still: noise alone mustn't look like marching
    assert out["step_test"]["steps"] <= 3


def test_dual_task_without_knees():
    _, _, out = run_sim(SimPerson(step_rate=1.0, count_slowdown=0.8, legs_visible=False), ["dual_task"])
    assert out["dual_task"]["change_percent"] == pytest.approx(-20, abs=6)
    assert out["dual_task"]["confidence"] == "low"


def test_standing_at_the_sit_prompt_recovers():
    person = SimPerson(stands_when_asked_to_sit=True, legs_visible=False)
    _, voice, out = run_sim(person, ["chair_stand"])
    assert sum("Please sit in the chair" in text for _, text in voice.said) == 2
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]


def test_only_like_is_compared_with_like(tmp_path):
    base = {"confidence": "low", "why": ""}
    R.save("P01", {"step_test": {"steps": 80}}, tmp_path)         # saved before methods existed
    last = R.last_results("P01", tmp_path)
    by_sway = {"step_test": {"steps": 90, "method": "upper_body", **base}}
    by_knee = {"step_test": {"steps": 90, "method": "full_body", **base}}
    assert R.rows(by_sway, last)[0][2] == ""
    assert R.rows(by_knee, last)[0][2] == "10 steps more than last time"
    R.save("P01", by_sway, tmp_path)
    assert R.rows(by_sway, R.last_results("P01", tmp_path))[0][2] == "same as last time"
