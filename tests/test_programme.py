"""Weeks with Renou: sessions that only move on when someone clicks, exercises that slowly get harder, and the questions about
health while setting up. With the simulated person: it shows the rules work as written, not that the steps suit real people."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import exercises  # noqa: E402
import lines as L  # noqa: E402
import results as R  # noqa: E402
from app import MORE, NEXT, SPACE, Session, speak  # noqa: E402
from programme import Programme  # noqa: E402
from screen import commands, state, under_the_clock  # noqa: E402
from sim import SimPerson, SimVoice  # noqa: E402

PAGES = Path(__file__).resolve().parents[1] / "web"
OK = {"confidence": "high", "why": "", "method": "upper_body"}


def reps(n, goal=None, **more):
    return {**OK, "count": n, "goal": goal or n, **more}


def day(plan, results, go="a", **more):
    plan.note(go, results, **more)
    return plan


def finish(session, person, keys=(SPACE,), voice=None, max_s=1500):
    """One session, from the clock and back to it. Returns what was said."""
    voice, keys, n = voice or SimVoice(), list(keys), session.sessions_done
    start = len(voice.said)
    while session.sessions_done == n:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        assert len(state(frame, session, voice)["caption"]) < 125
        keys = []
        assert frame.t < max_s, session.step.name
    return [text for _, text in voice.said[start:]]


# ---- the next session only begins when it's asked for
def test_opening_it_again_is_still_the_same_session(tmp_path):
    plan = Programme("P01", tmp_path)
    assert plan.session == 1 and not plan.next() and plan.session == 1             # nothing done yet
    for go in "abc":                                                               # opened, done, closed
        plan = day(Programme("P01", tmp_path), {"heel_raise": reps(10)}, go)
        R.save("P01", {"heel_raise": reps(10)}, folder=tmp_path, session=go, number=plan.session)
        assert plan.session == 1 and plan.last() == {} and plan.did
    assert Programme("P01", tmp_path).next() and Programme("P01", tmp_path).session == 2
    plan = Programme("P01", tmp_path)
    assert plan.last()["heel_raise"] and not plan.did and plan.good == {"heel_raise": 1}          # three goes, but one session
    assert len(R.history("P01", tmp_path)) == 3                                    # nothing is thrown away


def test_of_several_goes_the_last_one_counts():
    march = lambda n: {"step_test": {**OK, "steps": n, "seconds": 60}}
    plan = day(day(Programme(), march(40), "a"), march(50), "b")
    plan.next()
    day(plan, march(55), "c")
    assert plan.past() == {"step_test": {"upper_body, 60 s": [50]}}
    old = [{"results": march(30)}, {"results": march(31)}, {"results": march(40), "number": 1}, {"results": march(41), "number": 1}]
    assert R.past_of(old)["step_test"] == {"upper_body, 60 s": [30, 31, 41]}       # from before sessions had numbers: each its own


def test_the_button_is_what_moves_it_on():
    plan, person, voice = Programme(), SimPerson(legs_visible=False), SimVoice()
    session = Session(["heel_raise"], helper=False, program="confident", programme=plan, on_results=lambda r: None)
    session.update(person.read(session), False, [NEXT])
    assert session.step.name == "idle" and plan.session == 1                       # not before this one's been done
    finish(session, person, voice=voice)
    assert plan.session == 1 and session.can_go_on
    finish(session, person, voice=voice)                                           # Renou's own button: the same one again
    assert plan.session == 1 and session.count == 0 and plan.past() == {}
    session.update(person.read(session), False, [NEXT])
    assert plan.session == 2 and session.step.name == "uncover" and session.count == 1 and plan.last()["heel_raise"]
    session.update(person.read(session), False, [NEXT])
    assert plan.session == 2 and not session.can_go_on                             # and not in the middle of one


def test_the_button_is_in_the_prototype_and_not_in_the_product():
    room, js, link = [(PAGES / name).read_text() for name in ("room.html", "room.js", "link.js")]
    assert "Start next session" in room and 'send("key", "next")' in js and '"next"' not in link
    assert "next session" not in (PAGES / "index.html").read_text().lower()
    session = Session(program=None, programme=Programme())
    s = state(SimPerson().read(session), session, SimVoice())
    assert s["plan"] == {"session": 1, "did": False, "ready": False, "notes": ["The starting numbers."]}
    assert "next session" not in " ".join(commands(session, False))


# ---- a little more, over the weeks
def test_up_after_two_good_ones_and_one_at_a_time():
    plan, seen = Programme(), []
    for n in range(8):
        now = {k: C.GOALS[k][plan.levels.get(k, 0)] for k in ("heel_raise", "side_step", "back_step")}
        seen.append(tuple(now.values()))
        day(plan, {k: reps(v) for k, v in now.items()}, str(n)).next()
        assert len(plan.changes) <= 1
    assert seen[:6] == [(10, 10, 10), (10, 10, 10), (12, 10, 10), (12, 12, 10), (12, 12, 12), (14, 12, 12)]


def test_it_stops_at_the_most():
    plan = Programme()
    for n in range(40):
        day(plan, {"back_step": reps(C.GOALS["back_step"][plan.levels.get("back_step", 0)])}, str(n)).next()
    assert plan.levels == {"back_step": len(C.GOALS["back_step"]) - 1} and not plan.changes


@pytest.mark.parametrize("how, level", [
    (dict(results={"heel_raise": reps(6, 14, unfinished=True)}), 1), (dict(results={"heel_raise": reps(14)}, avoid={"heel_raise"}), 1),
    (dict(results={"heel_raise": None, "turn": {**OK}}, avoid={"heel_raise"}), 1),
    (dict(results={"heel_raise": reps(14, cues={"drop": 1})}), 2), (dict(results={"heel_raise": reps(14, assisted=True)}), 2),
    (dict(results={"heel_raise": reps(14)}, events=["stumble"]), 2), (dict(results={"heel_raise": reps(14)}, events=["dizzy"]), 1),
    (dict(results={"heel_raise": reps(14)}), 3), (dict(results={"heel_raise": reps(14)}, practice=False), 2)])
def test_what_makes_it_easier_the_same_or_harder(how, level):
    plan = Programme()
    plan.levels, plan.good = {"heel_raise": 2}, {"heel_raise": 1}
    day(plan, **how).next()
    assert plan.levels["heel_raise"] == level
    assert plan.changes == ({} if level == 2 else {"heel_raise": [14, C.GOALS["heel_raise"][level]]})


def test_easier_after_weeks_away():
    plan = Programme()
    plan.levels, plan.good = {"heel_raise": 2, "side_step:held": 1}, {"heel_raise": 5}
    day(plan, {"heel_raise": reps(14)}).next(away=True)
    assert plan.levels == {"heel_raise": 1, "side_step:held": 0}
    session = Session(program="confident", programme=day(Programme(), {"heel_raise": reps(10)}), last_day=date.today() - timedelta(days=30))
    assert session.away


def test_with_the_chair_and_without_are_apart():
    assert {name for name in C.GOALS if exercises.ALL[name].can_hold} == set(C.HOLDABLE)
    plan = Programme()
    for go in "ab":
        day(plan, {"heel_raise": reps(10, held=True)}, go).next()
    assert plan.levels == {"heel_raise:held": 1}
    held, free = (Session(program=p, programme=plan) for p in ("supported", "confident"))
    assert held.cal.goal("heel_raise", True) == 12 and free.cal.goal("heel_raise", False) == 10


@pytest.mark.parametrize("program", list(C.SESSIONS))
def test_a_whole_session_at_the_most(program):
    """Everything as far up as it goes: counted right, said right, and as long as it says beforehand."""
    plan = Programme()
    plan.session, plan.levels = 30, {k + h: len(v) - 1 for k, v in C.GOALS.items() for h in ("", ":held")}
    plan.changes = {"heel_raise" + ":held" * (program == "supported"): [16, 20]}
    out, person, voice = {}, SimPerson(legs_visible=False), SimVoice()
    session = Session(helper=False, program=program, programme=plan, on_results=out.update)
    said = " ".join(finish(session, person, voice=voice))
    for name in set(out) & set(C.GOALS):
        top = C.GOALS[name][-1]
        if name == "short_march":
            assert out[name]["seconds"] == top and "a minute and a half" in said
        else:
            assert out[name]["count"] == out[name]["goal"] == top and "unfinished" not in out[name] and f"{L.number(top)}." in said
    assert out["side_step"]["left"] == out["side_step"]["right"] == 10
    assert "Twenty today, four more than before. Stop whenever you like." in said and "{" not in said
    assert "Ten. That's halfway." in said and abs(voice.now / 60 - session.minutes(program)) < 1.2
    assert not set(L.split(said)) - set(L.fixed()) - {t for t in L.split(said) if any(c.isdigit() for c in t)}      # all recorded beforehand


def test_the_results_say_when_its_more_and_never_when_its_less():
    last = R.last_of([{"results": {"heel_raise": reps(12), "side_step": reps(12)}}])
    rows = R.rows({"heel_raise": reps(14), "side_step": reps(10)}, last)
    assert [row[2] for row in rows] == ["2 more than last time", ""]


# ---- health: while setting up, and only there
def set_up(answers, plan=None, session=None):
    person, voice, keys, seen = SimPerson(legs_visible=False), SimVoice(), [MORE], []
    session = session or Session(program=None, programme=plan)
    while not session.setups_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        s, keys = state(frame, session, voice), []
        if session.step.phase == "running" and not voice.speaking:
            if session.step.name == "where":
                keys = [SPACE]
            elif s["scene"] == "health":
                assert s["caption"] == L.HEALTH[session.step.number] and s["also"] == f"Question {session.step.number + 1} of 4"
                assert commands(session, False)["yes"][1] == "space" and commands(session, False)["no"][1] == "more"
                keys = [SPACE if answers[session.step.number] else MORE]
        if s["step"] not in seen:
            seen.append(s["step"])
        assert frame.t < 400, session.step.name
    return session, [text for _, text in voice.said], seen


def test_nothing_to_worry_about(tmp_path):
    plan = Programme("P01", tmp_path)
    session, said, seen = set_up([False] * 4, plan)
    assert seen[-6:] == ["health1", "health2", "health3", "health4", "cover", "idle"] and L.HEALTH_OK in said and L.HEALTH_FRAME not in said
    assert Programme("P01", tmp_path).health == "ok" and session.unwell is None
    assert plan.session == 1 and not plan.did                                      # setting up isn't a session
    said = finish(Session(["heel_raise"], helper=False, program="confident", programme=plan), SimPerson(legs_visible=False))
    assert L.FIRST_TIME in said and L.DOCTOR_FIRST not in said


@pytest.mark.parametrize("which", [0, 1, 2])
def test_a_doctor_first(tmp_path, which):
    session, said, _ = set_up([i == which for i in range(4)], Programme("P01", tmp_path))
    assert L.HEALTH_ASK in said and L.HEALTH_OK not in said and session.unwell == "health"
    kept = json.loads((tmp_path / "P01.plan.json").read_text())
    assert kept["health"] == "ask" and "chest" not in json.dumps(kept)             # not which question it was
    person, plan = SimPerson(legs_visible=False), Programme("P01", tmp_path)
    session = Session(program=None, programme=plan)
    frame = person.read(session)
    assert L.DOCTOR_ASK["health"] in under_the_clock(session, frame)
    session.update(frame, False, [SPACE])
    assert session.step.name == "doctor"
    while session.step.phase != "running" or session.t - session.entered < 2:
        session.update(person.read(session))
    session.update(person.read(session), False, [SPACE])
    while session.step.name == "doctor":
        session.update(person.read(session))
    assert Programme("P01", tmp_path).health == "told" and session.cal.gentle and session.unwell is None


def test_a_frame_means_the_chair_is_suggested(tmp_path):
    _, said, _ = set_up([False, False, False, True], Programme("P01", tmp_path))
    assert L.HEALTH_FRAME in said and L.HEALTH_OK in said
    session, person = Session(program=None, helper=False, programme=Programme("P01", tmp_path)), SimPerson(legs_visible=False)
    session.update(person.read(session), False, [SPACE])
    said = []
    while session.step.name != "support" or session.step.phase != "running":
        said += session.update(person.read(session))
    assert L.SUPPORT_GENTLE in said


def test_never_in_a_session():
    for program in (None, "checkup", "no_chair", *C.SESSIONS):
        assert not [s for s in Session(program=program).plan if s.name.startswith("health")]


def test_if_nobody_answers_the_place_is_still_found():
    person, voice, session, keys = SimPerson(legs_visible=False), SimVoice(), Session(program=None, programme=Programme()), [MORE]
    seen = set()
    while not session.setups_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = [SPACE] if session.step.name == "where" and session.step.phase == "running" and not voice.speaking else []
        seen.add(session.step.name)
        assert frame.t < 400
    assert "health1" in seen and "health2" not in seen and "cover" in seen and session.health == ""        # not asked, so the first session says it


def test_a_recording_remembers_how_far_up_they_were(tmp_path):
    from app import Recorder, replay
    plan, out, person, voice, keys = Programme(), [], SimPerson(legs_visible=False), SimVoice(), [SPACE]
    plan.levels = {"heel_raise": 1}
    session = Session(["heel_raise"], helper=False, program="confident", programme=plan, on_results=out.append)
    recorder = Recorder(tmp_path / "x.jsonl", helper=False, program="confident", levels=plan.levels)
    while not session.sessions_done:
        frame = person.read(session)
        voice.now = frame.t
        recorder.write(frame, voice.speaking, keys)
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = []
    recorder.close()
    assert out[0]["heel_raise"]["goal"] == 12 and replay(tmp_path / "x.jsonl", ["heel_raise"]) == out
