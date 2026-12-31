"""Logic tests with the simulated person. They show the rules work as written, not that
they match real people."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import lines as L  # noqa: E402
import results as R  # noqa: E402
from app import SPACE, Recorder, Session, replay, run_sim, speak  # noqa: E402
from pose_source import CameraSource  # noqa: E402
from sim import SimPerson, SimVoice  # noqa: E402


def test_full_session_large_space():
    person = SimPerson()
    session, voice, out = run_sim(person, space="large")
    assert list(out) == C.EXERCISES["large"]
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]
    assert abs(out["tug"]["seconds"] - person.truth["tug"]) <= 0.5
    assert out["balance"]["passed"] == 4
    assert out["step_test"]["steps"] == person.truth["step_test"]
    said = " ".join(text for _, text in voice.said)
    assert said.index(L.UNCOVER) < said.index(L.SIT["side"]) < said.index(L.COVER) < said.index(L.COVERED)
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
    assert sum(text == L.CHAIR for _, text in voice.said) == 2
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]      # a full, fresh 30 s


@pytest.mark.parametrize("space", ["small", "large"])
def test_record_replay_match(tmp_path, space):
    path = tmp_path / "run.jsonl"
    rec = Recorder(path, space, 165, helper=True)
    _, _, out = run_sim(SimPerson(legs_visible=False), recorder=rec, space=space, height_cm=165)
    rec.close()
    assert replay(path) == [out]


def test_keys_pause_skip_and_end():
    """Space pauses, s skips an exercise but not the set-up, Esc goes to results."""
    person, session = SimPerson(), Session(space="large", helper=True)

    def go(until, key=None):
        for _ in range(int(C.PRESS_GAP_S * 30) + 2):          # nobody presses twice in one moment on purpose
            session.update(person.read(session))
        session.update(person.read(session), False, [key] if key else [])
        for _ in range(3000):
            if until():
                return
            session.update(person.read(session))
        raise AssertionError(session.step.name)

    go(lambda: session.step.name == "sit", "space")
    go(lambda: session.paused == "key", "space")
    go(lambda: session.paused is None, "space")
    go(lambda: True, "skip")
    assert session.step.name == "sit"                     # everything after needs the set-up
    go(lambda: session.step.name == "chair_stand")
    go(lambda: session.step.name == "tug", "skip")
    go(lambda: session.step.name == "face", "skip")
    assert session.results == {"chair_stand": None, "tug": None}
    go(lambda: session.step.name == "balance")
    go(lambda: session.finishing, "end")                  # the first press asks, the second means it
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


@pytest.mark.parametrize("habit", [{}, {"turn_early": 1.0}, {"turn_short": 40}, {"turn_early": 1.0, "turn_short": 40},
                                   {"look_round": True}])
@pytest.mark.parametrize("seconds", [0.9, 1.6, 4.0])
def test_quick_turns_are_caught(habit, seconds):
    """Quick turners set off before "Go!" and stop before they're quite square. It's over as soon as they've stopped."""
    person = SimPerson(turn_seconds=(seconds, seconds), legs_visible=False, **habit)
    session, voice, out = run_sim(person, ["turn"])
    assert out["turn"]["right"] == pytest.approx(seconds, abs=0.2 + 0.15 * seconds)
    assert out["turn"]["left"] == pytest.approx(seconds, abs=0.2 + 0.15 * seconds)
    said = [(t, text) for t, text in voice.said]
    done = next(t for t, text in said if text == L.TURN_REST)
    assert done - person.told[0] < seconds + 9           # it used to sit there for another 25 seconds
    assert (L.GO in [text for _, text in said]) == ("turn_early" not in habit)


def test_turning_back_half_way_is_not_a_full_turn():
    _, _, out = run_sim(SimPerson(turn_half=True, legs_visible=False), ["turn"])
    assert (out["turn"]["right"], out["turn"]["left"]) == (None, None)


def test_a_slow_turn_with_a_pause_counts_in_full():
    class Pauses(SimPerson):
        def _turn(self, step):
            if step.go_t is None or step.sub != "turning":
                return 0.0
            t = self.t - step.go_t - 0.5                 # 40 degrees a second, with 2 seconds' rest at 40 degrees
            return math.radians(min(max(40 * (min(t, 1) + max(t - 3, 0)), 0), 360))
    _, _, out = run_sim(Pauses(legs_visible=False), ["turn"])
    assert out["turn"]["right"] == pytest.approx(11, abs=0.6)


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
    assert sum(text == L.REACH_STEPPED for _, text in voice.said) == 1
    assert len(out["reach"]["tries"]) == 3 and None not in out["reach"]["tries"]


def test_balance_without_feet():
    _, _, out = run_sim(SimPerson(balance_break=(1, 5.0), legs_visible=False), ["balance"])
    assert out["balance"]["holds"][0] == 10.0
    assert abs(out["balance"]["holds"][1] - 5.0) <= 1.0


def test_helper_key_ends_the_hold():
    person, session, done = SimPerson(legs_visible=False), None, []
    session = Session(["balance"], on_results=done.append, helper=True)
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
    """A poor camera picture, plus the small sway everyone has when standing. Steadied, as every camera picture is."""
    def read(self, session):
        frame = super().read(session)
        if frame.kp is not None:
            frame.kp[:, 0] += 0.02 * 0.2 * math.sin(2 * math.pi * 0.4 * frame.t)
        frame.bodies, frame.kp = [] if frame.kp is None else [frame.kp], None
        return frame


@pytest.mark.parametrize("noise", [0.003, 0.006])
def test_jittery_camera(noise):
    person = Jittery(noise=noise, legs_visible=False)
    _, _, out = run_sim(person)
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]
    assert out["balance"]["holds"] == [10.0] * 4
    assert abs(out["step_test"]["steps"] - person.truth["swings"]) <= 5


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_jitter_alone_is_not_marching(seed):
    """Up to about 5 times the jitter of the real tracker. At 10 times, standing still can count as steps (see README)."""
    _, _, out = run_sim(Jittery(noise=0.003, seed=seed, step_rate=0.0, knee_lift=0.0, legs_visible=False), ["step_test"])
    assert out["step_test"]["steps"] <= 3


def test_dual_task_without_knees():
    _, _, out = run_sim(SimPerson(step_rate=1.0, count_slowdown=0.8, legs_visible=False), ["dual_task"])
    assert out["dual_task"]["change_percent"] == pytest.approx(-20, abs=6)
    assert out["dual_task"]["confidence"] == "low"


def test_standing_at_the_sit_prompt_recovers():
    person = SimPerson(stands_when_asked_to_sit=True, legs_visible=False)
    _, voice, out = run_sim(person, ["chair_stand"])
    said = [text for _, text in voice.said]
    # It never says well done for something it didn't see, and it says why it goes back
    assert said.index(L.SIT["front"]) < said.index(L.SAT_MAYBE) < said.index(L.NO_RISE) < said.index(L.SIT_AGAIN) < said.index(L.SAT)
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]


def test_only_like_is_compared_with_like(tmp_path):
    base = {"confidence": "low", "why": ""}
    R.save("P01", {"step_test": {"steps": 80}}, tmp_path)         # saved before methods existed
    last = R.last_results("P01", tmp_path)
    by_sway = {"step_test": {"steps": 90, "method": "upper_body", **base}}
    by_knee = {"step_test": {"steps": 90, "method": "full_body", **base}}
    assert "last time" not in R.rows(by_sway, last)[0][2]
    assert R.rows(by_knee, last)[0][2] == "10 steps more than last time"
    R.save("P01", by_sway, tmp_path)
    assert R.rows(by_sway, R.last_results("P01", tmp_path))[0][2] == "same as last time"


def test_a_one_minute_march_is_not_compared_with_two():
    _, voice, out = run_sim(SimPerson(legs_visible=False), ["step_test"])
    new = out["step_test"]
    assert new["seconds"] == C.STEP_S == 60
    old = {"steps": 100, "method": new["method"]}              # saved when it was always 2 minutes
    assert "last time" not in R.rows(out, R.remember({}, {"step_test": old}))[0][2]
    assert R.rows(out, R.remember({}, out))[0][2] == "same as last time"
    assert not any("two minutes" in text for _, text in voice.said)


def test_alone_leaves_out_one_leg_and_the_helper():
    said = []
    for space in ("small", "large"):
        _, voice, out = run_sim(SimPerson(legs_visible=False), space=space, helper=False)
        assert out["balance"]["holds"] == [10.0] * 3 and not out["balance"]["discuss"]
        assert ("Balance", "3 of 3") in [tuple(r[:2]) for r in R.rows({"balance": out["balance"]})]
        said += [text for _, text in voice.said]
    assert L.STANCES[3] not in " ".join(said)
    assert not any("helper" in text.lower() for text in said)
    assert any("chair, so you can hold on" in text for text in said)


def test_three_stances_are_not_compared_with_four():
    last = {"balance": {"full_body": {"passed": 4}}}
    r = {"method": "full_body", "confidence": "medium", "why": "", "passed": 3, "discuss": False}
    assert "last time" not in R.rows({"balance": {**r, "stances": 3}}, last)[0][2]
    assert "last time" in R.rows({"balance": {**r, "stances": 4}}, last)[0][2]


def test_everything_said_was_recorded_ahead_unless_it_has_a_number():
    said = set()
    for kw in (dict(space="small"), dict(space="large"), dict(space="small", helper=False),
               dict(names=["dual_task", "chair_stand"])):
        for person in (SimPerson(), SimPerson(balance_break=(1, 4), step_on_first_reach=True, back_mistaken=True,
                                              stands_when_asked_to_sit=True, reach=0.2, legs_visible=False)):
            said |= {part for _, text in run_sim(person, **kw)[1].said for part in L.split(text)}
    late = {part for part in said if not any(c.isdigit() for c in part)} - set(L.fixed())
    assert not late
    assert max(map(len, said | set(L.fixed()))) < 100


def test_saved_after_every_exercise(tmp_path):
    """If Renou stops halfway, the finished exercises are already in the file, on one line per session."""
    seen = []

    def save(results):
        R.save("P01", results, tmp_path, session=session.id)
        seen.append([list(entry["results"]) for entry in R.history("P01", tmp_path)])

    R.save("P01", {"step_test": {"steps": 80}}, tmp_path)         # an earlier session, from before lines had an id
    session = Session(["arm_raise", "turn"], helper=True, on_progress=save)
    person, voice, keys = SimPerson(), SimVoice(), [SPACE]
    for _ in range(2):
        first = session.sessions_done
        while session.sessions_done == first:
            frame = person.read(session)
            voice.now = frame.t
            speak(voice, session, session.update(frame, voice.speaking, keys))
            keys = [SPACE] if session.step.name == "idle" else []
    one, two = ["arm_raise"], ["arm_raise", "turn"]
    assert seen == [[["step_test"], one], [["step_test"], two],
                    [["step_test"], two, one], [["step_test"], two, two]]
    assert [p.name for p in tmp_path.iterdir()] == ["P01.jsonl"]


def test_tracker_is_started_again_before_it_runs_out():
    """MediaPipe leaves memory behind for every picture until it's closed (TRACKER_MAX in config.py)."""
    class Tracker:
        closed = False

        def close(self):
            self.closed = True

    made = []
    source = object.__new__(CameraSource)
    source.new_landmarker = lambda: made.append(Tracker()) or made[-1]
    source.landmarker, source.tracked, source.on_gpu = source.new_landmarker(), C.TRACKER_TIDY, True
    source.refresh(after=C.TRACKER_TIDY)
    assert len(made) == 1
    source.refresh()                                              # a rest
    assert source.landmarker is made[1] and made[0].closed and not made[1].closed and source.tracked == 0
    source.refresh()                                              # nothing to clear
    source.tracked, source.on_gpu = C.TRACKER_MAX + 1, False      # only the graphics chip does this
    source.refresh()
    assert len(made) == 2
    assert C.TRACKER_MAX < 16384 / 2


def test_body_is_not_tracked_during_a_rest(monkeypatch):
    """The skeleton is off for the break, on again for the next exercise, and the results don't change."""
    def run(track_rests):
        out, tracked = [], {}
        session = Session(["arm_raise", "turn"], helper=True, on_results=out.append)
        person, voice, keys = SimPerson(), SimVoice(), [SPACE]
        while not session.sessions_done:
            step, needed = session.step.name, session.needs_body
            frame = person.read(session)
            if not needed and not (track_rests and step == "rest"):
                frame.kp = None
            tracked.setdefault(step, set()).add(needed)
            voice.now = frame.t
            speak(voice, session, session.update(frame, voice.speaking, keys))
            keys = []
        return out[0], tracked

    results, tracked = run(track_rests=False)
    assert tracked["rest"] == {False} and tracked["arm_raise"] == tracked["turn"] == tracked["sit"] == {True}
    assert tracked["idle"] == tracked["results"] == {False}
    assert all(results.values()) and results == run(track_rests=True)[0]
    monkeypatch.setattr(C, "FEED_MODE", "skeleton")               # no picture: the drawn person stays on screen
    assert run(track_rests=False)[1]["rest"] == {True}
