"""What the first recorded session (1 January 2027) showed was broken: the voice, the microphone, hearing itself, and the setting up."""
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import config as C  # noqa: E402
import lines as L  # noqa: E402
import pose as P  # noqa: E402
import tape as T  # noqa: E402
import voice as V  # noqa: E402
from app import Session  # noqa: E402
from calibrate import Calibration, SitCalibration, StandCalibration  # noqa: E402
from pose import Frame  # noqa: E402
from screen import commands, state  # noqa: E402
from sim import SimPerson  # noqa: E402
from understand import OTHER, answer, understand  # noqa: E402

RATE = 24000


def tone(seconds, rate=RATE):
    return (8000 * np.sin(np.arange(round(rate * seconds)) * 2 * np.pi * 220 / rate)).astype(np.int16)


def quiet(seconds, rate=RATE):
    return np.zeros(round(rate * seconds), np.int16)


# ---- the voice
def test_the_voice_isnt_stretched():
    assert C.VOICE_SPEED >= 0.85                   # below this it breaks up inside words. Pauses are what make it calm


def test_commas_get_longer_and_words_stay_whole():
    sound = np.concatenate([tone(.4), quiet(.08), tone(.3), quiet(.2), tone(.5)])          # a gap inside a word, and one at the comma
    out = V.breathe(sound, RATE, "Stop there, then.")
    assert len(out) - len(sound) == round(C.VOICE_COMMA_S * RATE)
    assert np.array_equal(out[200:round(.7 * RATE)], sound[200:round(.7 * RATE)])          # as it was, up to the comma
    for text in ("Stop there then.", "It costs 1,000."):
        assert V.breathe(sound, RATE, text) is sound
    assert len(V.breathe(np.concatenate([tone(.4), quiet(.08), tone(.3)]), RATE, "Stop, then.")) == round(.78 * RATE)


# ---- one microphone for everyone
@pytest.fixture
def streams(monkeypatch):
    import sounddevice as sd
    made = []

    class Stream:
        device = 3

        def __init__(self, **how):
            self.how, self.open = how, False
            made.append(self)

        def start(self):
            self.open = True

        def stop(self):
            self.open = False
        close = stop
    monkeypatch.setattr(sd, "InputStream", Stream)
    monkeypatch.setattr(sd, "query_devices", lambda number: {"name": f"Mic {number}"})
    return made


def test_the_recording_goes_on_when_the_wake_word_lets_go(streams):
    mic, wake, tape = V.Microphone(), [], []
    hear_wake, hear_tape = (lambda s, t: wake.append(s)), (lambda s, t: tape.append(s))
    mic.add(hear_wake)
    mic.add(hear_tape)
    assert len(streams) == 1 and streams[0].open
    now = SimpleNamespace(currentTime=0, inputBufferAdcTime=0)
    mic._on_audio(np.ones((3840, 1), np.int16), 3840, now, None)
    mic.remove(hear_wake)
    mic._on_audio(np.ones((3840, 1), np.int16), 3840, now, None)
    assert streams[0].open and len(wake) == 1 and len(tape) == 2
    mic.remove(hear_tape)
    assert not streams[0].open and mic.stream is None      # and it's closed once nobody listens


def test_a_microphone_that_goes_silent_is_opened_again(streams):
    mic = V.Microphone()
    mic.check()
    assert not streams
    mic.add(print)
    mic.check()
    assert len(streams) == 1
    mic.heard_at -= C.MIC_DEAD_S + 1
    mic.check()
    mic.check()
    assert len(streams) == 2 and not streams[0].open and streams[1].open


def test_every_third_sample_sounds_the_same():
    third = V.Third()
    t = np.arange(3840 * 5) / 48000
    low, high = (np.concatenate([third((8000 * np.sin(2 * np.pi * f * t)).astype(np.int16)[i:i + 3840]) for i in range(0, len(t), 3840)])[200:] for f in (1000, 11000))
    assert len(low) == 1280 * 5 - 200 and np.abs(low).max() == pytest.approx(8000, rel=.03) and np.abs(high).max() < 200


def test_the_video_has_renous_voice_only_once(tmp_path):
    np.concatenate([quiet(1), tone(1), quiet(2)]).astype("<i2").tofile(tmp_path / "voice")
    out = np.concatenate(list(T._under(iter([np.ones(48000, np.float32)] * 4), tmp_path / "voice")))
    at = lambda s: out[round(s * 48000)]           # noqa: E731
    assert at(.5) == at(3) == 1 and at(1.5) == at(2.2) == pytest.approx(T.ROOM)
    assert np.concatenate(list(T._under(iter([np.ones(4800, np.float32)]), tmp_path / "none"))).min() == 1


# ---- hearing a person, and not itself
@pytest.mark.skipif(not shutil.which("say") or not (Path(app.__file__).parent / C.COMMAND_MODEL).exists(),
                    reason="needs macOS and the speech model")
def test_it_doesnt_answer_its_own_voice(tmp_path):
    ears, session = V.Commands(), Session()
    session._enter(next(i for i, step in enumerate(session.plan) if step.name == "who"))
    session.step.phase = "running"
    question = commands(session, False)

    def spoken(text):
        path = tmp_path / "said.wav"
        subprocess.run(["say", "-o", str(path), "--data-format=LEI16@16000", "--", text], check=True)
        with wave.open(str(path)) as w:
            return V.trim(np.frombuffer(w.readframes(w.getnframes()), np.int16), 16000)
    renou = spoken("Are you on your own today?") // 3

    def heard(*after):
        sound, end, out = np.concatenate([quiet(.5, 16000), renou, *after, quiet(2, 16000)]), .5 + len(renou) / 16000, []
        ears.reset()
        for i in range(0, len(sound) - 1280, 1280):
            t = (i + 1280) / 16000
            ears.quiet_at = lambda: end if t >= end else float("inf")
            said = ears.hear(sound[i:i + 1280], t)
            hit, unclear = answer(said, question, True, lambda phrase: False) if said else (None, False)
            out += [hit[0]] if hit else ["?"] * unclear
        return out
    assert heard() == []                           # it used to say "I didn't catch that" to itself
    assert heard(quiet(.3, 16000), spoken("Just me")) == ["Just me"]             # answering straight away used to be missed
    assert heard(quiet(1.5, 16000), spoken("The kettle is boiling over there")) in (["?"], ["?", "?"])


def test_small_words_stuck_to_a_command():
    known = {p: p for p in V.phrases()}
    word = lambda *text: understand([(w, 1.0) for w in text], {p: [p, p] for p in known})          # noqa: E731
    assert word("is", "stop")[0] == "stop" and word("finish", "you")[0] == "finish" and word("it", "help")[0] == "help"
    assert word("i'm", "tired")[0] == "i'm tired" and word("[unk]", "skip") is None and word("it") is None
    session = {"just pain": ["My chest hurts", "chest"], "chest pain": ["My chest hurts", "chest"]}
    assert understand([("just", 1), ("pain", 1)], session) and not understand([(OTHER, 1), ("just", 1), ("pain", 1), (OTHER, 1)], session)
    assert V.calls_for_help("helper") and V.calls_for_help("just pain")          # what "help" and "chest pain" mostly sound like to it


# ---- getting set up
def body(hip, size=.30, knees=None):
    """Facing Renou, with their hips this far down the picture."""
    kp = np.zeros((33, 3))
    for ids, y, wide in (((P.L_SHOULDER, P.R_SHOULDER), hip - size, .3 * size), ((P.L_HIP, P.R_HIP), hip, .2 * size), ((P.L_KNEE, P.R_KNEE), knees, .2 * size)):
        if y is not None:
            for i, side in zip(ids, (1, -1)):
                kp[i] = .9 + side * wide, y, 1
    return kp


def run(step, parts):
    """`parts`: [seconds, hips from, hips to, size from, size to]. Nobody is talking."""
    said, t = [], 0.0
    step.phase, step.asked_at = "running", 0.0
    for seconds, a, b, small, large in parts:
        for i in range(round(seconds * 30)):
            share, t = i / (seconds * 30), t + 1 / 30
            step.update(Frame(t=t, kp=body(a + (b - a) * share, small + (large - small) * share)), False)
            said += step.take_speech()
            if step.phase == "outro":
                return said
    return said


def test_walking_away_from_the_mac_isnt_sitting_down():
    """Leaning in to press a button, then walking back to the chair, with Renou tilted up. It said "Perfect." to someone on their feet."""
    cal = Calibration()
    assert run(SitCalibration(cal), [(4, .62, .73, .41, .33), (6, .73, .75, .33, .30), (8, .75, .75, .30, .30)]) == [L.SAT_MAYBE] and cal.sat is None
    cal = Calibration()
    assert run(SitCalibration(cal), [(3, .75, .75, .30, .30), (1.5, .75, .96, .30, .23), (8, .96, .96, .23, .23)]) == [L.SAT] and cal.sat is True


def test_sitting_down_late_puts_the_seat_right():
    """Its idea of the seat was where they'd been standing. So they could never be standing up, and it asked for ever."""
    cal = Calibration()
    cal.store_seat(body(.75), np.array([.9, .75]))
    cal.sat = True
    said = run(StandCalibration(cal), [(4, .75, .75, .30, .30), (1, .75, .96, .30, .23), (1.5, .96, .96, .23, .23), (1, .96, .75, .23, .30), (8, .75, .75, .30, .30)])
    assert said == [L.STOOD] and cal.sit_y == pytest.approx(.96, abs=.02) and cal.stand_y == pytest.approx(.75, abs=.02)


def test_the_coach_waits_while_it_says_what_to_know():
    session, person = Session(helper=False, program="confident", new=True), SimPerson()
    session._begin()
    session._enter(next(i for i, step in enumerate(session.plan) if step is SitCalibration))
    frame = person.read(session)
    pose = lambda text: state(frame, session, SimpleNamespace(speaking=True, sentence=text, line=(text, 0)))["pose"]        # noqa: E731
    assert pose(L.split(L.FIRST_TIME)[1]) == "start" and pose(L.split(L.SIT["front"])[0]) == ""
