"""With a helper in the picture: Renou follows the right person, notices when the helper is in the way or helps,
and never counts the helper's movements. Uses a simulated pair; real people still have to be tried."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config as C  # noqa: E402
import lines as L  # noqa: E402
import pose as P  # noqa: E402
import results as R  # noqa: E402
from app import HELPED, SPACE, Recorder, Session, replay, run_sim, speak  # noqa: E402
from follow import Follow, HandUp, clothes, touching  # noqa: E402
from pose import Frame  # noqa: E402
from screen import commands, state  # noqa: E402
from sim import SimPair, SimPerson, SimVoice  # noqa: E402

MINE, THEIRS = [55.0, 45, 20, 40, 40, 18], [30.0, -20, -30, 28, -18, -28]


def play(person, session, each=lambda s, frame: None):
    voice, keys = SimVoice(), [SPACE]
    while not session.sessions_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = each(session, frame) or []
        assert frame.t < 1500, (session.step.name, session.paused)
    return [text for _, text in voice.said]


def results_of(person, names, each=lambda s, frame: None, **kw):
    out = []
    said = play(person, Session(names, on_results=out.append, helper=True, **kw), each)
    return (out[0] if out else {}), said


# ---- the whole session
@pytest.mark.parametrize("space, alike", [("small", False), ("small", True), ("large", False)])
def test_a_helper_standing_by_changes_nothing(space, alike):
    """Even dressed alike, as long as both can be seen."""
    person = SimPair(alike=alike, legs_visible=False)
    out, said = results_of(person, None, space=space)
    assert list(out) == C.EXERCISES[space] and all(out.values())
    assert out["chair_stand"]["count"] == person.truth["chair_stand"]
    assert out["balance"]["holds"] == [10.0] * 4
    assert abs(out["step_test"]["steps"] - person.truth["swings"]) <= 2
    assert not any(r.get("assisted") for r in out.values())
    assert not set(said) & {L.TROUBLE["blocked"], L.AGAIN, L.ASSISTED, L.LOST_YOU}
    assert alike or L.TROUBLE["unsure"] not in said     # alike, they may have to lift a hand again after jumping about
    assert said.count(L.MEET) == 1


def test_the_skeleton_is_never_the_helpers():
    """However the two bodies are ordered, the one followed is the person."""
    person = SimPair([("chair_stand", "cross", 5.0, 2.0)], legs_visible=False)
    friend, off = [], []

    def each(session, frame):
        if frame.kp is not None and session.follow.locked and len(frame.bodies) == 2:
            mine = next(b for b, look in zip(frame.bodies, frame.looks) if look[0] == 55.0)
            off.append(abs(P.hip(frame.kp)[0] - P.hip(mine)[0]))
        friend.append(session.follow.locked and len(frame.bodies or []) == 1 and frame.kp is not None)
    results_of(person, ["chair_stand"], each)
    assert max(off) < 0.05 and person.blocked and not any(friend)


@pytest.mark.parametrize("name, again", [("chair_stand", L.CHAIR), ("arm_raise", L.ARMS), ("balance", None), ("turn", None)])
def test_in_the_way_pauses_and_does_it_again(name, again):
    person, paused = SimPair([(name, "cross", 6.0 if name != "arm_raise" else 1.0, 3.0)], legs_visible=False), []

    def each(session, frame):
        if session.paused:
            paused.append(session.paused)
            shown = state(frame, session, SimVoice())
            assert shown["scene"] == "paused" and shown["caption"] in L.TROUBLE_NOW.values()
            assert ["Carry on", "space"] == shown["button"]
    out, said = results_of(person, [name], each)
    assert set(paused) == {"helper"} and person.blocked
    assert said.count(L.TROUBLE["blocked"]) == 1 and said.count(L.AGAIN) == 1
    assert out[name] and not out[name].get("assisted") and out[name]["confidence"] != "low"
    if again:
        assert said.count(again) == 1                  # not explained all over again
    if name == "chair_stand":
        assert out[name]["count"] == person.truth[name]
    if name == "balance":                              # only the stance that was interrupted
        assert out[name]["holds"] == [10.0] * 4 and said.count(L.STANCES[0]) == 2 and said.count(L.STANCES[1]) == 1


def test_passing_by_quickly_doesnt_stop_anything():
    person = SimPair([("chair_stand", "cross", 5.0, 0.4)], legs_visible=False)
    out, said = results_of(person, ["chair_stand"])
    assert person.blocked and L.AGAIN not in said and out["chair_stand"]["count"] == person.truth["chair_stand"]


def test_redoing_has_an_end():
    """After REDO_MAX whole exercises it carries on, and says not to trust the result."""
    person = SimPair([("chair_stand", "cross", 4.0, 2.0)] * 6, legs_visible=False)
    out, said = results_of(person, ["chair_stand"])
    assert said.count(L.AGAIN) == C.REDO_MAX
    assert out["chair_stand"]["confidence"] == "low" and "in the way" in out["chair_stand"]["why"]


# ---- assisted
def test_a_hand_from_the_helper_marks_it_as_assisted():
    person = SimPair([("balance", "touch", 6.0, 1.5)], legs_visible=False)
    out, said = results_of(person, ["arm_raise", "balance"])
    assert out["balance"]["assisted"] and out["balance"]["assisted_by"] == ["seen"]
    assert "assisted" not in out["arm_raise"] and said.count(L.ASSISTED) == 1
    assert out["balance"]["holds"] == [10.0] * 4       # noted, not interrupted
    assert [r[0] for r in R.rows(out)] == ["Arm raise", "Balance (with a hand)"]


def test_a_brush_isnt_help():
    out, _ = results_of(SimPair([("balance", "touch", 6.0, 0.3)], legs_visible=False), ["balance"])
    assert "assisted" not in out["balance"]


@pytest.mark.parametrize("when", ["go", "rest"])
def test_a_key_puts_a_wrong_mark_right(when):
    """Nobody has to say it: Renou notices. But whoever runs the session can change what it noted, either way."""
    saved, pressed = [], []

    def each(session, frame):
        assert not any("helped" in p for p in commands(session, False))
        name = "arm_raise" if when == "go" else getattr(session.step, "name", "")
        ready = session.assisted.get("balance") if when == "go" else session.step.name == "rest"
        if ready and not pressed:
            pressed.append(name)
            return [HELPED]
    out, _ = results_of(SimPair([("balance", "touch", 3.0, 4.0)], legs_visible=False), ["balance", "turn"], each,
                        on_progress=lambda r: saved.append({k: bool(v.get("assisted")) for k, v in r.items()}))
    assert "assisted" not in out["balance"] and "assisted_by" not in out["balance"]      # even while still touching
    assert "assisted" not in out["turn"] and saved[-1] == {"balance": False, "turn": False}

    pressed.clear()
    out, _ = results_of(SimPair(legs_visible=False), ["balance", "turn"],
                        lambda s, f: pressed.append(1) or [HELPED] if s.step.name == "rest" and not pressed else None)
    assert out["balance"]["assisted_by"] == ["said"] and "assisted" not in out["turn"]


def test_the_tv_shows_both_and_where_they_hold_on():
    person, rings, seen_both = SimPair([("balance", "touch", 6.0, 1.5)], legs_visible=False), [], []

    def each(session, frame):
        s = state(frame, session, SimVoice())
        if session.step.name == "meet":
            assert s["other"] is s["touch"] is None
        if s["scene"] == "go":
            seen_both.append(bool(s["kp"] and s["other"]))
            if s["touch"]:
                rings.append(frame.t)
                assert s["assisted"] and P.dist(s["touch"], frame.kp[P.L_ELBOW, :2]) < 0.05
                assert P.dist(P.hip(frame.other), P.hip(frame.kp)) > 0.2           # not the same one twice
    results_of(person, ["arm_raise", "balance"], each)
    assert np.mean(seen_both) > 0.98 and 0.8 < rings[-1] - rings[0] < 1.5


def test_help_still_counts_after_starting_again():
    person = SimPair([("chair_stand", "touch", 2.0, 1.5), ("chair_stand", "cross", 8.0, 2.0)], legs_visible=False)
    out, said = results_of(person, ["chair_stand"])
    assert L.AGAIN in said and out["chair_stand"]["assisted"]


def test_assisted_is_only_compared_with_assisted():
    r = {"method": "upper_body", "confidence": "high", "why": "", "count": 12, "discuss": False}
    last = R.remember({}, {"chair_stand": {**r, "count": 9}})
    assert R.rows({"chair_stand": r}, last)[0][2] == "3 stands more than last time"
    assert "last time" not in R.rows({"chair_stand": {**r, "assisted": True}}, last)[0][2]


def test_nobody_is_asked_on_their_own():
    _, voice, out = run_sim(SimPerson(legs_visible=False), ["arm_raise"], helper=False)
    assert L.MEET not in [text for _, text in voice.said] and out["arm_raise"]


# ---- who's who
def pair(t, x=0.6, other=0.96, order=(0, 1), looks=(MINE, THEIRS), up=()):
    person = SimPerson(noise=0)
    bodies = []
    for i, at in enumerate((x, other)):
        person.arm = (160.0, 0.0) if i in up else (0.0, 0.0)
        if at is None:
            bodies.append(None)
            continue
        kp = person._front(0.0, 0.0)
        kp[:, 0] += at - 0.89
        bodies.append(kp)
    keep = [i for i in order if bodies[i] is not None]
    return Frame(t=t, bodies=[bodies[i] for i in keep], looks=[looks[i] for i in keep])


def locked(looks=(MINE, THEIRS)):
    follow, frame = Follow(), pair(0.0, looks=looks)
    follow(frame)
    follow.lock(frame, 0)
    return follow


def x_of(frame):
    return None if frame.kp is None else round(float(P.hip(frame.kp)[0]), 2)


def test_it_finds_them_again_by_their_clothes():
    """Both leave, for a minute, and come back having changed places."""
    follow = locked()
    follow(gone := pair(1.0, x=None, other=None))
    assert gone.kp is None and gone.trouble == ""
    follow(back := pair(60.0, x=0.96, other=0.6, order=(1, 0)))
    assert x_of(back) == 0.96
    follow(only := pair(90.0, x=None, other=0.96))     # just the helper, where the person was
    assert only.kp is None and only.other is not None


def test_dressed_alike_it_asks_rather_than_guesses():
    follow, said = locked((MINE, MINE)), set()
    for i in range(30):
        follow(pair(i / 10, looks=(MINE, MINE)))
    for i in range(30):
        follow(frame := pair(60 + i / 10, x=0.7, other=0.86, looks=(MINE, MINE)))
        assert frame.kp is None
        said.add(frame.trouble)
    assert said - {""}


def test_lifting_a_hand_again_puts_it_right():
    """Lost track of two people dressed alike, in the middle of an exercise."""
    person, session, voice = SimPair(alike=True, legs_visible=False), Session(["chair_stand"], helper=True), SimVoice()
    keys, lifted = [SPACE], False
    while not session.sessions_done and voice.now < 300:
        frame = person.read(session)
        voice.now = frame.t
        if session.step.name == "chair_stand" and session.step.phase == "running" and not lifted:
            session.follow.me.t = session.follow.other.t = -1000.0         # as if out of sight for ages
            session.follow.me.at = session.follow.other.at = np.array([9.0, 0.5])
        lifted |= session.paused == "helper" and session.trouble == "unsure"
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = []
    said = [text for _, text in voice.said]
    assert L.TROUBLE["unsure"] in said and L.AGAIN in said and session.sessions_done


def test_one_hand_up_from_one_person():
    hand = HandUp()
    assert [hand.update(i / 10, pair(0, up=(1,), order=(i % 2, 1 - i % 2)).bodies) is None for i in range(15)] == [True] * 10 + [False] * 5
    hand = HandUp()
    assert all(hand.update(i / 10, pair(0, up=(0, 1)).bodies) is None for i in range(30)) and hand.both


def test_if_lifting_a_hand_is_hard():
    """Nobody lifts a hand. Once it's been offered, being alone in the picture will do."""
    class Stiff(SimPair):
        def read(self, session):
            frame = super().read(session)
            if session.step.name == "meet":
                for kp in frame.bodies:
                    kp[[P.L_WRIST, P.R_WRIST], 1] = 0.7
                if session.step.times and len(frame.bodies) == 2:
                    i = next(i for i, look in enumerate(frame.looks) if look[0] == 55.0)
                    frame.bodies, frame.looks = [frame.bodies[i]], [frame.looks[i]]
            return frame
    out, said = results_of(Stiff(legs_visible=False), ["chair_stand"])
    assert sum(L.MEET_OTHERWISE in s for s in said) == 1 and out["chair_stand"]


def test_what_counts_as_touching():
    frame = pair(0.0, other=0.96)
    me, helper = frame.bodies
    assert not touching(me, helper)                    # side by side, arms down
    helper[[P.R_WRIST, P.R_INDEX], :2] = P.shoulder(me) + [0.07, 0.03]
    assert touching(me, helper) and touching(me, helper, own_hands=False)
    bigger = helper.copy()                             # a lot nearer the camera, so not beside them
    bigger[:, :2] = P.shoulder(me) + (helper[:, :2] - P.shoulder(me)) * 1.6
    assert not touching(me, bigger)
    me, helper = pair(0.0, other=0.96).bodies          # holding on to the helper's forearm
    me[[P.L_WRIST, P.L_INDEX], :2] = helper[[P.R_ELBOW, P.R_WRIST], :2].mean(axis=0) + [-0.02, 0]
    assert touching(me, helper) and not touching(me, helper, own_hands=False)
    me, helper = pair(0.0, other=0.74).bodies          # an arm round their back: the hand is hidden, so it's worked out
    helper[[P.R_WRIST, P.R_INDEX], :2] = P.hip(me) - [0, 0.08]
    helper[[P.R_WRIST, P.R_INDEX], 2] = 0.1
    assert touching(me, helper)[1] is False
    helper[[P.R_WRIST, P.R_INDEX], :2] = helper[P.R_SHOULDER, :2] + [0.02, 0.1]          # just hidden behind their own back
    assert not touching(me, helper)
    me, helper = pair(0.0, other=0.9).bodies           # holding their hand, so it can't be seen
    helper[[P.R_WRIST, P.R_INDEX], :2] = P.hip(me) + [0.12, -0.08]
    assert not touching(me, helper)
    me[[P.L_WRIST, P.L_INDEX], 2] = 0.1
    assert touching(me, helper)[1] is False
    me[[P.L_WRIST, P.L_INDEX], :2] = P.hip(me) - [0, 0.05]                             # hidden by their own body
    assert not touching(me, helper)


def test_colour_of_clothes():
    image = np.full((720, 1280, 3), 200, np.uint8)
    me, helper = pair(0.0).bodies
    image[:, :1010 * 720 // 1280], image[:, 1010 * 720 // 1280:] = (30, 30, 200), (200, 60, 30)
    a, b = clothes(image, me), clothes(image, helper)
    assert len(a) == 6 and np.linalg.norm(np.subtract(a, b)) > 2 * C.FOLLOW_LOOKS_APART
    me[:, 0] += 5
    assert clothes(image, me) is None                  # out of the picture


# ---- around it
def test_recording_a_pair_replays_the_same(tmp_path):
    path = tmp_path / "run.jsonl"
    rec = Recorder(path, "small", 165, helper=True)
    person = SimPair([("balance", "touch", 6.0, 1.5), ("arm_raise", "cross", 1.0, 2.0)], legs_visible=False)
    _, _, out = run_sim(person, ["arm_raise", "balance"], recorder=rec, height_cm=165)
    rec.close()
    assert replay(path, ["arm_raise", "balance"]) == [out] and out["balance"]["assisted"]


def test_only_glances_during_a_rest():
    """No skeleton in a rest, but with a helper a look 3 times a second keeps the lock, even dressed alike."""
    person, session, voice, keys = SimPair(alike=True, legs_visible=False), Session(["arm_raise", "turn"], helper=True), SimVoice(), [SPACE]
    looks = rests = 0
    while not session.sessions_done:
        frame = person.read(session)
        frame.image = np.zeros((9, 16, 3), np.uint8)
        resting = session.step.name == "rest"
        if not (session.needs_body or session.glance_due(frame.t)):
            frame.bodies = None
        rests += resting
        looks += resting and frame.bodies is not None
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        assert not resting or frame.kp is frame.other is None
        keys = []
    said = [text for _, text in voice.said]
    assert 0.05 < looks / rests < 0.15 and not set(said) & set(L.TROUBLE.values())


def test_two_trackers_only_with_a_helper():
    """One each. The second gets the first person painted out until it has someone, and never counts them twice."""
    from pose_source import CameraSource
    me, helper = pair(0.0, x=0.6, other=0.96).bodies
    made, given = [], []

    class Tracker:
        def __init__(self):
            self.finds = None
            made.append(self)

        def close(self):
            pass

        def detect_for_video(self, image, ms):
            given.append((self, image))
            found = [] if self.finds is None else [[type("L", (), dict(x=x / (16 / 9), y=y, visibility=v)) for x, y, v in self.finds]]
            return type("Out", (), {"pose_landmarks": found, "segmentation_masks": None})

    source = object.__new__(CameraSource)
    source.cv2 = __import__("cv2")
    source.mp = type("mp", (), {"Image": lambda **k: k["data"].copy(), "ImageFormat": type("F", (), {"SRGB": 0, "SRGBA": 1})})
    source.people = source.looking_for = 1
    source.new_landmarker = Tracker
    source.landmarker, source.tracked, source.on_gpu, source.want_mask, source.last_ms = Tracker(), 0, False, False, -1
    room = np.full((540, 960, 3), 200, np.uint8)
    chest = tuple(int(v * 540) for v in P.shoulder(me) + [0, 0.05])
    room[chest[1], chest[0]] = 0

    def look(t):
        given.clear()
        source._pose(frame := Frame(t=t, image=room.copy()), 16 / 9)
        return len(frame.bodies), [image[chest[1], chest[0], 0] < 50 for _, image in given]        # is the first person in it?

    assert look(0) == (0, [True]) and len(made) == 1
    source.people = 2
    look(0.1)
    first, second = made[1:]
    first.finds = second.finds = me                    # it only found the same one again
    assert look(1.0) == (1, [True, False]) and look(1.03) == (1, [True])               # and doesn't try every picture
    second.finds = helper
    assert look(2.0) == (2, [True, False]) and look(2.03) == (2, [True, True])         # once found, the real picture
    first.finds = helper                               # the first one lost its person and went to the helper
    assert look(2.06)[0] == 1
    source.people = 1
    assert look(3.0)[1] == [True] and len(made) == 4 and source.second is None


def test_everything_said_was_recorded_ahead():
    said = set()
    for events in ([("arm_raise", "cross", 1.0, 2.0)], [("arm_raise", "touch", 1.0, 1.5)]):
        said |= {part for text in results_of(SimPair(events), ["arm_raise"])[1] for part in L.split(text)}
    assert not said - set(L.fixed()) and max(map(len, L.fixed())) < 100
