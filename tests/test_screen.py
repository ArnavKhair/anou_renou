"""The screen's state, the rests between exercises, and the local server that shows them."""
import json
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import config as C  # noqa: E402
import results as R  # noqa: E402
from app import MORE, SKIP, SPACE, PageWindow, Session, speak  # noqa: E402
from screen import commands, sentence, state  # noqa: E402
from sim import SimPerson, SimVoice  # noqa: E402
from voice import Speaker, phrases  # noqa: E402
from web import PAGES, WebScreen  # noqa: E402


def play(person, session, on_state, max_s=1500, answer=MORE):
    voice, keys = SimVoice(), [SPACE]
    while not session.sessions_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = on_state(state(frame, session, voice, sim=True), frame) or []
        if session.step.name in ("who", "support") and session.step.phase == "running":
            keys = [answer]
        assert frame.t < max_s, session.step.name


@pytest.mark.parametrize("space, legs, program, answer", [
    ("small", False, "checkup", MORE), ("small", True, "checkup", MORE), ("large", True, "checkup", MORE),
    ("small", False, "no_chair", SPACE), ("small", False, None, SPACE), ("small", True, None, MORE)])       # both everyday sessions, after both questions
def test_every_moment_can_be_shown(space, legs, program, answer):
    scenes, captions = set(), set()

    def check(s, frame):
        json.dumps(s, default=lambda v: v.item())      # what web.py does; anything odder than NumPy fails
        scenes.add(s["scene"])
        captions.add(s["caption"])
        if s["scene"] in ("idle", "who", "results", "goodbye"):
            assert s["kp"] is None
        assert s["progress"] is None or 0 <= s["progress"] <= 1.001

    play(SimPerson(legs_visible=legs), Session(space=space, program=program), check, answer=answer)
    march = {"ask"} if program or answer == MORE else set()            # the easy march with the chair has no second minute
    assert scenes == {"idle", "who", "setup", "learn", "place", "ready", "go", "done", "rest", "results", "goodbye"} | march
    assert max(map(len, captions)) < 125, max(captions, key=len)      # three lines at most


def test_captions_follow_the_voice():
    text = "Well done. That took 11.0 seconds. Have a rest."
    assert sentence(text, 0) == "Well done."
    assert sentence(text, 2.0) == "That took 11.0 seconds."
    assert sentence(text, 60) == "Have a rest."


def rest_times(press=None):
    """Seconds spent in each rest, pressing one key as each begins."""
    times, last = [], [None]

    def watch(s, frame):
        new = s["scene"] == "rest" and last[0] != "rest"
        if new:
            times.append([frame.t, frame.t])
        elif s["scene"] == "rest":
            times[-1][1] = frame.t
        last[0] = s["scene"]
        return [press] if new and press else []

    play(SimPerson(), Session(["chair_stand", "arm_raise", "turn"]), watch)
    return [b - a for a, b in times]


def test_rests():
    assert rest_times() == pytest.approx([C.REST_S] * 2, abs=0.2)
    assert rest_times(MORE) == pytest.approx([C.REST_S + C.MORE_REST_S] * 2, abs=0.2)
    assert max(rest_times(SPACE)) < 0.2


def test_no_rest_after_a_skip():
    person, session, voice = SimPerson(), Session(["chair_stand", "arm_raise"], helper=True), SimVoice()
    keys = [SPACE]
    while session.step.name != "chair_stand":
        session.update(person.read(session), False, keys)
        keys = []
    session.update(person.read(session), False, [SKIP])
    assert session.step.name == "arm_raise"


def test_recordings_from_before_rests_still_line_up(tmp_path):
    path = tmp_path / "old.jsonl"
    path.write_text('{"space": "small", "height_cm": 165}\n')
    assert app.recorded_settings(path)["rest_s"] == 0


def test_trend_uses_like_with_like(tmp_path):
    for n, method in ((9, "upper_body"), (30, "full_body"), (11, "upper_body")):
        R.save("P01", {"chair_stand": {"count": n, "method": method}, "turn": None}, tmp_path)
    past = R.past_values("P01", tmp_path)
    assert R.trend("chair_stand", {"count": 12, "method": "upper_body"}, past) == [9, 11, 12]
    assert R.trend("five_stand", {"seconds": 9.0, "method": "upper_body"}, past) == []
    assert R.trend("turn", None, past) == []


# ---- the server
@pytest.fixture
def web():
    screen = WebScreen(open_window=False)
    yield screen
    screen.close()


def read_packet(url):
    with urllib.request.urlopen(url + "stream", timeout=5) as r:
        words, picture = struct.unpack("<II", r.read(8))
        return json.loads(r.read(words)), r.read(picture)


def test_stream_keeps_words_and_picture_together(web):
    web.show({"n": np.bool_(True)}, np.full((720, 1280, 3), 90, np.uint8))
    words, picture = read_packet(web.url)
    assert words == {"n": True} and picture[:2] == b"\xff\xd8"


def test_only_the_secret_address_works(web):
    port = web.server.server_port
    for url in (f"http://127.0.0.1:{port}/", f"http://127.0.0.1:{port}/guess/stream", web.url + "../app.py",
                web.url + "%2e%2e/app.py", web.url + "key/format"):
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(url, timeout=5, data=b"" if "key" in url else None)
        assert e.value.code == 404
    assert web.server.server_address[0] == "127.0.0.1"


def test_buttons_reach_the_session(web):
    urllib.request.urlopen(web.url + "key/space", data=b"", timeout=5)
    assert web.take_keys() == ["space"] and web.take_keys() == []


def test_picture_only_leaves_during_a_session():
    window = PageWindow(open_window=False)
    sent = []
    window.web.show = lambda s, image: sent.append((s["scene"], image is not None))
    person, session, voice, keys = SimPerson(), Session(["arm_raise"], helper=True), SimVoice(), [SPACE]
    try:
        while not session.sessions_done:
            frame = person.read(session)
            frame.image = np.zeros((9, 16, 3), np.uint8)
            voice.now = frame.t
            speak(voice, session, session.update(frame, voice.speaking, keys))
            keys = []
            window.show(frame, session, voice, True, False, 0)
    finally:
        window.close()
    assert not any(image for scene, image in sent if scene in ("idle", "results", "goodbye"))
    assert any(image for scene, image in sent if scene == "go")


# ---- is someone there to help?
@pytest.mark.parametrize("key, alone", [(SPACE, True), (MORE, False)])
def test_who_is_there_has_to_be_answered(key, alone):
    person, session = SimPerson(), Session(["balance"])
    session.update(person.read(session), False, [SPACE])
    while session.step.name != "who" or session.step.phase != "running":
        session.update(person.read(session))
    session.update(person.read(session), False, [SPACE])            # Start pressed twice isn't an answer
    for _ in range(int(20 / 0.04)):
        said = session.update(person.read(session))
        assert session.step.name == "who"                            # nothing starts until it's answered
    big, now = state(person.read(session), session, SimVoice())["button"], commands(session, False)
    assert big == ["Just me", "space"] == now["yes"] and now["no"] == now["someone's with me"] == ["Someone's with me", "more"]
    said = session.update(person.read(session), False, [key])
    assert session.hush and session.cal.alone == alone and len(said) + len(session.update(person.read(session))) == 1 + alone         # a check-up is safer with someone there
    while session.step.name != "balance":
        session.update(person.read(session))
    assert state(person.read(session), session, SimVoice())["alone"] == alone


@pytest.mark.parametrize("key, program", [(SPACE, "supported"), (MORE, "confident")])
def test_holding_on_picks_the_session(key, program):
    person, session = SimPerson(), Session(program=None)
    session.update(person.read(session), False, [SPACE])
    while session.step.name != "support":                            # the other question comes first
        session.update(person.read(session), False, [MORE] if session.step.phase == "running" else [])
    for _ in range(60):
        session.update(person.read(session))
    s = state(person.read(session), session, SimVoice())
    assert (s["scene"], s["cards"], s["picked"]) == ("who", ("With my chair", "Without it"), None)
    said = commands(session, False)
    assert said["yes"] == ["With my chair", "space"] and said["no"] == ["Without it", "more"]
    session.update(person.read(session), False, [key])
    assert state(person.read(session), session, SimVoice())["picked"] == (0 if key == SPACE else 1)
    while session.step.name in ("who", "support"):
        session.update(person.read(session))
    assert [c.name for c in session.plan if c.name in app.exercises.ALL] == C.SESSIONS[program]
    assert session.cal.hold == (key == SPACE) and not session.cal.alone
    session._reset()                                                 # next time it's asked again
    assert "support" in [c.name for c in session.plan] and not session.cal.hold


def test_the_large_space_only_has_the_check_up():
    with pytest.raises(SystemExit):
        Session(space="large", program=None)


def test_nobody_answers():
    person, session = SimPerson(), Session(["balance"])
    session.update(person.read(session), False, [SPACE])
    while session.step.name != "who":
        session.update(person.read(session))
    start = session.t
    while session.step.name != "idle":
        session.update(person.read(session))
        assert session.t - start < C.WHO_WAIT_S + 1
    assert session.t - start >= C.WHO_WAIT_S and not session.sessions_done


def test_foot_moved_is_only_offered_with_a_helper():
    def offered(answer):
        seen = set()
        play(SimPerson(), Session(["balance"]), lambda s, f: seen.update(k for _, k in s["small"]), answer=answer)
        return "foot" in seen
    assert offered(MORE) and not offered(SPACE)


# ---- the TV, the physical buttons and voice
def test_nothing_on_the_tv_can_be_clicked():
    page, script = (PAGES / "index.html").read_text(), (PAGES / "page.js").read_text()
    assert not re.search(r"<(button|a|input|select)\b", page)
    assert "onclick" not in script and '"button"' not in script


def test_every_word_on_the_tv_is_a_command_and_a_button():
    """Whatever the TV offers can be said, and all but the helper's own has a button on Renou."""
    room = (PAGES / "room.html").read_text()
    printed = dict(re.findall(r'data-key="(\w+)" aria-label="([^"]+)"', room))
    offered = set()

    def check(s, frame):
        for label, key in filter(None, [s["button"], *s["small"]]):
            offered.add((label, key))

    play(SimPerson(), Session(["chair_stand", "balance", "step_test"], program=None), check)
    for label, key in offered:
        if label == "Start":
            continue                       # started with the wake word instead
        assert label.lower() in phrases(), label
        assert key == "foot" or key in printed, label
        # Printed as the TV says it, or an answer to a question that's on the TV, or beside its mark at the clock and the results
        assert key in ("foot", "space") or printed[key] in label or label in (
            "Someone's with me", "With my chair", "Without it", "That's enough", "Move on", "I need help", "Help", "Set up", "Send", "Go back")
    assert {k for _, k in offered} == {"space", "skip", "more", "end", "foot"}


def session_at(name):
    person, session = SimPerson(), Session(["chair_stand", "arm_raise"], helper=True)
    keys = [SPACE]
    while session.step.name != name:
        session.update(person.read(session), False, keys)
        keys = []
    return person, session


def test_commands_only_work_when_they_make_sense():
    person, session = session_at("chair_stand")
    assert commands(session, False)["stop"] == ["Pause", "space"]
    assert "carry on" not in commands(session, False)
    session.update(person.read(session), False, [SPACE])
    assert session.paused
    now = commands(session, False)
    assert "pause" not in now and now["stop"][1] == "repeat"            # saying it twice mustn't start things again
    assert now["carry on"] == ["Carry on", "space"]
    assert commands(Session(), False) == {C.WAKE_PHRASE.lower(): [C.WAKE_PHRASE, "wake"]}


@pytest.mark.parametrize("name", ["sit", "stand"])
def test_skip_waits_until_set_up_is_done(name):
    """One press here used to skip every exercise and go straight to empty results."""
    person, session = session_at(name)
    for keys in ([SKIP], [SPACE], [SKIP]):                 # running, then paused
        for _ in range(int(C.PRESS_GAP_S * 30) + 2):
            session.update(person.read(session))
        session.update(person.read(session), False, keys)
        assert session.step.name == name and "skip" not in commands(session, False)
        assert "finish" in commands(session, False)
    assert session.paused


def test_renou_doesnt_obey_itself():
    voice = Speaker.__new__(Speaker)
    voice.recent = [["Lovely. I'm ready.", 0.0]]
    assert not voice.echoes("i'm ready")                   # said long ago
    voice.recent = [["Lovely. I'm ready.", float("inf")]]
    assert voice.echoes("i'm ready") and not voice.echoes("pause")
    voice.recent = [["If turning makes you dizzy, say skip.", time.monotonic() - C.ECHO_S - .1], ["There's no hurry.", float("inf")]]
    assert not voice.echoes("skip")                        # still talking, but not about that any more
    voice.recent = [["Now, not yet.", float("inf")]]
    assert not voice.echoes("no")                          # whole words only


@pytest.fixture
def studio(monkeypatch, tmp_path):
    """Renou's real voice code with a stand-in voice and loudspeaker. Returns (what was made, what was played)."""
    import voice as V
    made, played = [], []

    class Voice:
        name = "stand-in"

        def __call__(self, text):
            made.append(text)
            return np.full(12000, 9000, np.int16), 24000

    class Stream:
        """Holds 340 ms and plays it at the right speed."""
        def __init__(self, **_):
            self.until = 0.0

        def start(self):
            self.until = time.monotonic() + 0.05    # a new stream has silence to get rid of first

        @property
        def write_available(self):
            return int(8160 - max(self.until - time.monotonic(), 0) * 24000)

        def write(self, sound):
            self.until = max(self.until, time.monotonic()) + len(sound) / 24000
            if sound.any():
                played.append(len(sound))

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "sounddevice", type("sounddevice", (), {"OutputStream": Stream}))
    monkeypatch.setattr(V, "open_voice", Voice)
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(V.L, "fixed", lambda: ["Well done.", "Go!"])
    return made, played


def finish(voice, on_moment=lambda: None):
    start = time.monotonic()
    while voice.speaking:
        on_moment()
        time.sleep(0.005)
        assert time.monotonic() - start < 10


def test_captions_show_exactly_what_is_being_said(studio):
    made, played = studio
    voice, shown = Speaker(), []
    voice.say("Well done. You did 12.")
    finish(voice, lambda: shown.append(voice.sentence))
    assert list(dict.fromkeys(filter(None, shown))) == ["Well done.", "You did 12."]
    assert sum(played) == 2 * 12000 and voice.sentence == ""


def test_lines_are_kept_but_never_ones_with_someones_numbers(studio, tmp_path):
    made, _ = studio
    voice = Speaker()
    voice.say("Well done. You did 12.")
    voice.say("Go!")
    finish(voice)
    assert sorted(made) == ["Go!", "Well done.", "You did 12."]
    assert len(list((tmp_path / "cache").glob("*"))) == 2
    voice = Speaker()                                       # next time they're played, not made again
    voice.say("Well done.")
    finish(voice)
    assert len(made) == 3


def test_hush_stops_now_and_forgets_the_rest(studio):
    _, played = studio
    voice = Speaker()
    voice.say("Well done. You did 12.")
    voice.say("Go!")
    while not played:
        time.sleep(0.005)
    voice.hush()
    voice.say("Go!")                                        # said after the hush, so it still counts
    finish(voice)
    assert sum(played) < 2 * 12000                           # part of the first sentence, then "Go!"


def test_commands_can_be_clicked_in_the_prototype(web):
    urllib.request.urlopen(web.url + "said/hey%20jarvis", data=b"", timeout=5)
    urllib.request.urlopen(web.url + "said/more%20rest", data=b"", timeout=5)
    assert web.take_said() == ["hey jarvis", "more rest"] and web.take_said() == []
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(web.url + "said/open%20the%20door", data=b"", timeout=5)


def test_the_buttons_never_get_the_picture(web):
    web.show({"n": 1}, np.full((720, 1280, 3), 90, np.uint8))
    with urllib.request.urlopen(web.url + "words", timeout=5) as r:
        words, picture = struct.unpack("<II", r.read(8))
        assert json.loads(r.read(words)) == {"n": 1} and picture == 0


def test_with_a_tv_connected_the_buttons_get_their_own_window(monkeypatch, capsys):
    import web as W
    opened = []
    monkeypatch.setattr(WebScreen, "_open", lambda self, page, *extra: opened.append((page, extra)))
    monkeypatch.setattr(W, "second_display", lambda: (1512, -98))
    WebScreen(tv=True).close()
    assert opened[0] == ("", ("--window-position=1512,-98", "--start-fullscreen"))
    assert opened[1][0] == "room.html#buttons"
    opened.clear()
    monkeypatch.setattr(W, "second_display", lambda: None)      # no TV after all: say so, and still work
    WebScreen(tv=True).close()
    assert [page for page, _ in opened] == ["room.html"] and "No second display" in capsys.readouterr().out


@pytest.mark.skipif(not shutil.which("say") or not (Path(app.__file__).parent / C.COMMAND_MODEL).exists(),
                    reason="needs macOS and the speech model")
def test_hearing_commands(tmp_path):
    from understand import understand
    from voice import Commands
    ears, anything = Commands(), {p: [p, p] for p in phrases()}

    def hear(text):
        path = tmp_path / "said.wav"
        subprocess.run(["say", "-o", str(path), "--data-format=LEI16@16000", "--", text], check=True)
        with wave.open(str(path)) as w:
            sound = bytes(9600) + w.readframes(w.getnframes()) + bytes(48000)
        said = [s for i in range(0, len(sound), 2560) if (s := ears.hear(sound[i:i + 2560]))]
        assert said and not ears.hearing
        return [" ".join(w for w, _ in s.words) for s in said if understand(s.words, anything)]

    assert hear("Pause") == ["pause"] and hear("Carry on") == ["carry on"] and hear("Foot moved") == ["foot moved"]
    assert hear("Just me") == ["just me"] and hear("Someone's with me") == ["someone's with me"]
    assert hear("No") == ["no"] and hear("Yes") == ["yes"]
    assert hear("We could skip lunch today") == [] and hear("Did you finish your tea?") == []
    assert hear("I helped her with the shopping") == []
