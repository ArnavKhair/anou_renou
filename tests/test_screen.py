"""The screen's state, the rests between exercises, and the local server that shows them."""
import json
import re
import shutil
import struct
import subprocess
import sys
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


def play(person, session, on_state, max_s=1500):
    voice, keys = SimVoice(), [SPACE]
    while not session.sessions_done:
        frame = person.read(session)
        voice.now = frame.t
        speak(voice, session, session.update(frame, voice.speaking, keys))
        keys = on_state(state(frame, session, voice, sim=True), frame) or []
        assert frame.t < max_s, session.step.name


@pytest.mark.parametrize("space, legs", [("small", False), ("small", True), ("large", True)])
def test_every_moment_can_be_shown(space, legs):
    scenes, captions = set(), set()

    def check(s, frame):
        json.dumps(s, default=lambda v: v.item())      # what web.py does; anything odder than NumPy fails
        scenes.add(s["scene"])
        captions.add(s["caption"])
        if s["scene"] in ("idle", "uncover", "results", "cover"):
            assert s["kp"] is None
        assert s["progress"] is None or 0 <= s["progress"] <= 1.001

    play(SimPerson(legs_visible=legs), Session(space=space), check)
    assert scenes == {"idle", "uncover", "setup", "learn", "place", "ready", "go", "done", "rest", "results", "cover"}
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
    assert rest_times(MORE) == pytest.approx([2 * C.REST_S] * 2, abs=0.2)
    assert max(rest_times(SPACE)) < 0.2


def test_no_rest_after_a_skip():
    person, session, voice = SimPerson(), Session(["chair_stand", "arm_raise"]), SimVoice()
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
    person, session, voice, keys = SimPerson(), Session(["arm_raise"]), SimVoice(), [SPACE]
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
    assert not any(image for scene, image in sent if scene in ("idle", "uncover", "results", "cover"))
    assert any(image for scene, image in sent if scene == "go")


# ---- the TV, the physical buttons and voice
def test_nothing_on_the_tv_can_be_clicked():
    page, script = (PAGES / "index.html").read_text(), (PAGES / "page.js").read_text()
    assert not re.search(r"<(button|a|input|select)\b", page)
    assert "onclick" not in script and '"button"' not in script


def test_every_word_on_the_tv_is_a_command_and_a_button():
    """Whatever the TV offers can be said, and all but "Foot moved" has a button on Renou."""
    room = (PAGES / "room.html").read_text()
    printed = dict(re.findall(r'data-key="(\w+)" aria-label="([^"]+)"', room))
    offered = set()

    def check(s, frame):
        for label, key in filter(None, [s["button"], *s["small"]]):
            offered.add((label, key))

    play(SimPerson(), Session(["chair_stand", "balance"]), check)
    for label, key in offered:
        if label == "Start":
            continue                       # started with the wake word instead
        assert label.lower() in phrases(), label
        assert key == "foot" or key in printed, label
        assert key in ("foot", "space") or printed[key] == label      # printed exactly as the TV says it
    assert {k for _, k in offered} == {"space", "skip", "more", "end", "foot"}


def session_at(name):
    person, session = SimPerson(), Session(["chair_stand", "arm_raise"])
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
    assert "pause" not in now and "stop" not in now       # saying it twice mustn't start things again
    assert now["carry on"] == ["Carry on", "space"]
    assert commands(Session(), False) == {C.WAKE_PHRASE.lower(): [C.WAKE_PHRASE, "wake"]}


def test_renou_doesnt_obey_itself():
    voice = Speaker.__new__(Speaker)
    voice.recent = [["Lovely. I'm ready.", 0.0]]
    assert not voice.echoes("i'm ready")                   # said long ago
    voice.recent = [["Lovely. I'm ready.", float("inf")]]
    assert voice.echoes("i'm ready") and not voice.echoes("pause")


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
    from voice import Commands
    ears = Commands()

    def hear(text):
        path = tmp_path / "said.wav"
        subprocess.run(["say", "-o", str(path), "--data-format=LEI16@16000", "--", text], check=True)
        with wave.open(str(path)) as w:
            sound = bytes(9600) + w.readframes(w.getnframes()) + bytes(48000)
        return [p for i in range(0, len(sound), 2560) if (p := ears.hear(sound[i:i + 2560]))]

    assert hear("Pause") == ["pause"] and hear("Carry on") == ["carry on"] and hear("Foot moved") == ["foot moved"]
    assert hear("We could skip lunch today") == [] and hear("Did you finish your tea?") == []
