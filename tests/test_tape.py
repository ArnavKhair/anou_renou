"""Test mode: what's recorded, on one clock, and that none of it happens without `--test`."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import av
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import lines as L  # noqa: E402
import tape as T  # noqa: E402
from app import Session, Who  # noqa: E402
from onboarding import Place  # noqa: E402
from pose import Frame  # noqa: E402
from sim import SimPerson  # noqa: E402
from web import WebScreen  # noqa: E402

RED, BLUE = (0, 0, 255), (255, 0, 0)               # as OpenCV has them


def window_video(path, seconds=3):
    """What the page sends: H.264 and Opus in a Matroska file."""
    with av.open(str(path), "w", format="matroska") as out:
        v, a = out.add_stream("libx264", rate=30, options={"bf": "0"}), out.add_stream("libopus", rate=48000, layout="stereo")
        v.width, v.height, v.pix_fmt = 192, 122, "yuv420p"
        for i in range(seconds * 30):
            out.mux(v.encode(av.VideoFrame.from_ndarray(np.full((122, 192, 3), i, np.uint8), format="rgb24")))
        for i in range(seconds * 50):
            quiet = av.AudioFrame.from_ndarray(np.zeros((1, 1920), np.int16), format="s16", layout="stereo")
            quiet.sample_rate, quiet.pts = 48000, i * 960
            out.mux(a.encode(quiet))
        out.mux(v.encode())
        out.mux(a.encode())
    return path.read_bytes()


def heard(path):
    """The sound of a file, 48 kHz."""
    return np.concatenate(list(T._sound(path)))


def loud(sound, start, end):
    return float(np.abs(sound[round(start * 48000):round(end * 48000)]).mean())


def pictures(path):
    with av.open(str(path)) as f:
        return [(p.time, p.to_ndarray(format="bgr24")) for p in f.decode(video=0)]


def beep(rate, seconds):
    return (8000 * np.sin(np.arange(round(rate * seconds)) * 2 * np.pi * 440 / rate)).astype(np.int16)


@pytest.fixture
def recorded(tmp_path):
    """Three seconds: the voice at 1 s, someone talking at 2 s, and the camera turning from red to blue at 1.5 s."""
    tape = T.Tape(mic=False, folder=tmp_path / "recordings")
    tape.start()
    assert tape.take("begin")
    t0 = tape.t0
    tape.mic = T.Track(tape.folder / T.MIC, T.RATE, t0)
    for i in range(20):
        tape.voice(beep(T.VOICE_RATE, .5)[i * 600:(i + 1) * 600], t0 + 1 + i * .025 + .004 * (i % 3))      # never exactly on time
    tape.mic.put(beep(T.RATE, .5), t0 + 2)
    for i in range(90):
        tape.look(Frame(t=i / 30, image=np.full((72, 128, 3), RED if i < 45 else BLUE, np.uint8)), t0 + i / 30)
        while tape.film.todo.full():               # these come faster than from a real camera
            time.sleep(.01)
    data = window_video(tmp_path / "window.mkv")
    for at in range(0, len(data), 5000):
        assert tape.take("more", data[at:at + 5000])
    return tape


def test_everything_is_on_one_clock(recorded):
    folder = recorded.folder
    recorded.toggle()
    assert recorded.status()["stopping"] and recorded.take("end")
    recorded.close()
    assert sorted(p.name for p in folder.iterdir()) == ["camera.mp4", "microphone.m4a", "renou.mp4"]
    for name in ("renou.mp4", "camera.mp4"):
        sound = heard(folder / name)
        assert loud(sound, 1.05, 1.45) > .1 and loud(sound, 2.05, 2.45) > .1, name
        assert max(loud(sound, 0, .95), loud(sound, 1.55, 1.95), loud(sound, 2.55, 2.9)) < .005, name
    alone = heard(folder / "microphone.m4a")
    assert loud(alone, 1.05, 1.45) < .005 < loud(alone, 2.05, 2.45)
    window, camera = pictures(folder / "renou.mp4"), pictures(folder / "camera.mp4")
    assert len(window) == 90 and window[-1][0] == pytest.approx(89 / 30, abs=.05)
    assert len(camera) == 90
    for t, picture in camera:
        b, _, r = picture.mean(axis=(0, 1))
        if abs(t - 1.5) > .05:
            assert (r > b) == (t < 1.5), t
    s = recorded.status()
    assert not s["on"] and not s["wanted"] and s["saved"] and f"recordings/{folder.parent.name}/{folder.name}." in s["note"]


def test_a_recording_that_was_cut_off_is_finished_the_next_time(recorded):
    """Terminal was closed: nothing was ended, and the last piece is missing."""
    folder, root = recorded.folder, recorded.root
    assert T.left_behind(root) == []               # it's still this one's
    recorded.film.close()
    for f in (recorded.screen, recorded.voice_track, recorded.mic):
        f.close()
    screen = (folder / T.SCREEN).read_bytes()
    (folder / T.SCREEN).write_bytes(screen[:len(screen) * 3 // 4])
    (folder / T.PIECES).write_text(json.dumps({"pid": 99999999}))
    assert T.left_behind(root) == [folder]
    T.put_together(folder)
    assert len(pictures(folder / "renou.mp4")) > 30 and T.left_behind(root) == []


def test_folders_are_named_by_day_and_then_time(tmp_path):
    from datetime import datetime
    names = [T.new_folder(tmp_path, datetime(2027, 1, 5, 20, 34, s)).relative_to(tmp_path).as_posix() for s in (0, 20, 59)]
    assert names == ["01-05-2027/20.34", "01-05-2027/20.34 (2)", "01-05-2027/20.34 (3)"]
    assert T.new_folder(tmp_path, datetime(2027, 1, 5, 8, 5)).name == "08.05"


def test_the_pieces_are_kept_if_it_goes_wrong(tmp_path):
    tape = T.Tape(mic=False, folder=tmp_path)
    tape.start()
    assert tape.take("begin") and tape.take("more", b"this isn't a video") and tape.take("end")
    folder = tape.folder
    tape.close()
    assert "Couldn't" in tape.status()["note"] and (folder / T.SCREEN).exists() and (folder / T.PIECES).exists()


def test_it_says_so_when_the_window_cant_be_recorded(tmp_path, monkeypatch):
    tape = T.Tape(mic=False, folder=tmp_path)
    tape.start()
    assert tape.take("failed", b"NotAllowedError: no") and "NotAllowedError" in tape.status()["note"]
    tape.start()                                   # and if there's no answer at all
    monkeypatch.setattr(T, "START_S", -1)
    tape.look(Frame(t=0), time.monotonic())
    s = tape.status()
    assert not s["wanted"] and "didn't start" in s["note"] and not list(tmp_path.iterdir())
    assert not tape.take("begin") and not tape.take("more", b"x")          # too late


def test_a_window_that_goes_quiet_doesnt_lose_the_rest(recorded, monkeypatch):
    monkeypatch.setattr(T, "QUIET_S", -1)
    recorded.look(Frame(t=4), time.monotonic())
    folder = recorded.folder
    recorded.close()
    assert not recorded.on and (folder / "renou.mp4").exists()


def test_joints_are_only_kept_from_the_clock_on(tmp_path):
    for at_clock in (True, False):
        tape = T.Tape(mic=False, folder=tmp_path / str(at_clock), body=lambda path: app.Recorder(path))
        tape.start()
        tape.take("begin")
        tape.look(Frame(t=0), time.monotonic(), at_clock)
        assert bool(tape.body) == at_clock
        tape.take("end")
        tape.close()


def test_only_test_mode_answers_the_page(tmp_path):
    web = WebScreen(open_window=False)
    try:
        def post(what, data=b""):
            try:
                return urllib.request.urlopen(web.url + f"tape/{what}", data=data, timeout=5).status
            except urllib.error.HTTPError as e:
                return e.code
        assert post("begin") == 404
        web.tape = T.Tape(mic=False, folder=tmp_path)
        assert post("begin") == 409                # nobody asked
        web.tape.start()
        assert post("begin") == 200 and post("begin") == 409 and post("more", b"abc") == 200 and post("anything") == 404
        web.tape.screen.flush()
        assert (web.tape.folder / T.SCREEN).read_bytes() == b"abc"
        web.tape.close()
    finally:
        web.close()


def test_the_browser_may_only_record_itself_in_test_mode(monkeypatch):
    import web as W
    commands = []
    monkeypatch.setattr(W.shutil, "which", lambda path: path)

    class Popen:
        def __init__(self, command, **how):
            commands.append(command)

        def poll(self):
            return None

        def terminate(self):
            pass

        def wait(self, timeout):
            pass
    monkeypatch.setattr(W.subprocess, "Popen", Popen)
    for test in (False, True):
        WebScreen(test=test).close()
    assert ["--auto-accept-this-tab-capture" in c for c in commands] == [False, True]


def test_renou_never_says_it_keeps_nothing_in_test_mode():
    for new in (True, False):
        for taped in (True, False):
            session = Session(new=new, taped=taped)
            said = Who(session.cal).ask
            assert ("never video" in said) == (new and not taped) and ("recording" in said) == (new and taped)
            place = Place(session.cal)
            place.update(SimPerson().read(session), False)
            said = " ".join(place.take_speech())
            assert ("never video" in said) == (new and not taped) and ("recording" in said) == (new and taped)
    for line in (L.WATCHING_TAPED, L.HEALTH_WHY_TAPED):
        assert set(L.split(line)) <= set(L.fixed())


def test_results_stay_apart(monkeypatch, tmp_path):
    """The real loop, with the simulated person, as far as the folder it would use."""
    import results as R
    monkeypatch.setattr(R, "FOLDER", R.FOLDER)

    class Stop(Exception):
        pass

    def stop(*a, **k):
        raise Stop
    monkeypatch.setattr(app, "PageWindow", stop)
    real = R.FOLDER
    for flags, folder in ((["--sim"], real), (["--sim", "--test"], T.FOLDER / "results")):
        monkeypatch.setattr(sys, "argv", ["app.py", *flags])
        with pytest.raises(Stop):
            app.main()
        assert R.FOLDER == folder
    assert not os.path.commonpath([T.FOLDER, real]) == str(real)


def test_the_microphone_is_put_where_it_was_heard(tmp_path):
    """`_on_audio` is what the sound card calls: it's told how long ago the sound came in."""
    from types import SimpleNamespace
    from voice import Microphone
    tape, mic = T.Tape(folder=tmp_path), Microphone()
    mic.users = (tape._heard,)
    tape.t0 = time.monotonic() - 1
    tape.mic = T.Track(tmp_path / "mic", T.RATE, tape.t0)
    mic._on_audio(np.ones((480, 1), np.int16), 480, SimpleNamespace(currentTime=5.0, inputBufferAdcTime=4.5), None)
    tape.mic.close()
    first = np.flatnonzero(np.fromfile(tmp_path / "mic", "<i2"))[0] / T.RATE
    assert first == pytest.approx(.5, abs=.03)


def test_the_panel_names_the_microphone(tmp_path, monkeypatch):
    import sounddevice as sd

    class Stream:
        device = 3

        def __init__(self, **how):
            pass
        start = stop = close = lambda self: None
    monkeypatch.setattr(sd, "InputStream", Stream)
    monkeypatch.setattr(sd, "query_devices", lambda number: {"name": f"Mic {number}"})
    tape = T.Tape(folder=tmp_path)
    tape.start()
    tape.take("begin")
    tape.look(Frame(t=0), time.monotonic())
    assert "Microphone: Mic 3." in tape.status()["note"]
    tape.close()


def test_the_page_says_how_long_ago_it_began(tmp_path):
    tape = T.Tape(mic=False, folder=tmp_path)
    tape.start()
    before = time.monotonic()
    assert tape.take("begin", b"300.5")
    assert tape.t0 == pytest.approx(before - .3, abs=.05)
    tape.close()


def test_with_a_camera_the_whole_way(monkeypatch, tmp_path, capfd):
    """The real loop, with someone standing in for the camera, the voice and the page."""
    import pose_source
    import results as R
    import threading
    import voice
    import chair_check
    from sim import SimPerson, SimVoice
    out, pages = tmp_path / "recordings", []

    class Camera(SimPerson):
        people = 1

        def __init__(self, number):
            super().__init__()
            self.start, self.session = time.monotonic(), None

        def read(self):
            time.sleep(1 / 60)
            frame = super().read(sessions[0])
            frame.t, frame.image = round(time.monotonic() - self.start, 4), np.full((72, 128, 3), RED, np.uint8)
            return frame

        def refresh(self, after=0):
            pass

        def close(self):
            pass

    class Quiet(SimVoice):
        speaking = property(lambda self: False)
    sessions, make, window = [], app.Session, app.PageWindow

    def session(*a, **k):
        sessions.append(make(*a, **k))
        return sessions[-1]

    def page(*a, **k):
        pages.append(window(*a, **k))
        threading.Thread(target=the_page, args=(pages[-1].web,), daemon=True).start()
        return pages[-1]

    def the_page(web):
        def post(what, data=b""):
            return urllib.request.urlopen(web.url + what, data=data, timeout=5)
        while not (web.tape and web.tape.wanted):
            time.sleep(.01)
        post("tape/begin", b"0")
        post("tape/more", window_video(tmp_path / "window.mkv"))
        post("key/space")
        time.sleep(1)
        post("key/quit")
    for thing, name, new in ((pose_source, "CameraSource", Camera), (voice, "Speaker", Quiet), (app, "Session", session), (app, "PageWindow", page),
                             (chair_check, "chair_in_view", lambda image: None), (app, "FOLDER", out), (T, "FOLDER", out), (R, "FOLDER", R.FOLDER),
                             (sys, "argv", ["app.py", "--test", "--no-mic", "--no-open", "--participant", "P01"])):
        monkeypatch.setattr(thing, name, new)
    app.main()
    folder, = [f.parent for f in out.glob("*/*/renou.mp4")]
    assert sorted(p.name for p in folder.iterdir()) == ["body.jsonl", "camera.mp4", "renou.mp4"], capfd.readouterr()
    assert len(pictures(folder / "camera.mp4")) > 20
    assert app.recorded_settings(folder / "body.jsonl")["space"] and [k for *_, k in app.recorded(folder / "body.jsonl") if k] == [["space"]]
    assert R.FOLDER == out / "results" and sessions[0].taped
