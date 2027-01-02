"""Renou's voice (Kokoro, a natural-sounding open model) and ears: openWakeWord for the wake word, then
Vosk for a short list of commands. Both run on this Mac and keep no sound.

    python voice.py --say "Hello"
    python voice.py --test-wake
    python voice.py --test-commands
"""
import argparse
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from collections import deque, namedtuple
from concurrent.futures import Future
from pathlib import Path

import numpy as np

import config as C
import lines as L


CACHE = Path(__file__).parent / "voice-cache"


class Kokoro:
    """The natural voice: an open model that runs on this Mac, with no internet."""

    def __init__(self):
        model, voices = (Path(__file__).parent / p for p in C.VOICE_MODEL)
        if not (model.exists() and voices.exists()):
            raise FileNotFoundError("the voice isn't downloaded")
        self.files = str(model), str(voices)
        self.model = None                          # it takes a second to load, and the app has to wait while it does
        self.name = f"{C.VOICE} {C.VOICE_SPEED} {C.VOICE_COMMA_S}"

    def load(self):
        if self.model is None:
            from kokoro_onnx import Kokoro as Model
            self.model = Model(*self.files)

    def __call__(self, text):
        self.load()
        sound, rate = self.model.create(text, voice=C.VOICE, speed=C.VOICE_SPEED, lang="en-us")
        return breathe((np.clip(sound, -1, 1) * 32767).astype(np.int16), rate, text), rate


class MacVoice:
    """The Mac's built-in voice, for when the natural one isn't there."""
    name = f"say {C.SAY_VOICE} {C.SAY_RATE}"

    def __init__(self):
        if shutil.which("say") is None:
            raise FileNotFoundError("this computer has no built-in voice")

    def __call__(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "line.wav"
            voice = ["-v", C.SAY_VOICE] if C.SAY_VOICE else []
            subprocess.run(["say", "-r", str(C.SAY_RATE), *voice, "-o", str(path), "--data-format=LEI16@24000",
                            "--", text], check=True, timeout=20)
            return read_wav(path)


def open_voice():
    for kind in (Kokoro, MacVoice):
        try:
            return kind()
        except Exception as e:
            print(f"{'The natural voice' if kind is Kokoro else 'Speech'} is off ({e}). "
                  "Run `python setup_models.py`.")
    return None


def read_wav(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16), w.getframerate()


def trim(sound, rate):
    """Without the silence at either end, so that "Go!" starts the clock on time."""
    loud = np.flatnonzero(np.abs(sound.astype(int)) > 250)
    return sound[max(loud[0] - rate // 100, 0):loud[-1] + rate // 12] if len(loud) else sound


def breathe(sound, rate, text, least=0.12):
    """Longer pauses at the commas: silence is put into the longest gaps, as many as there are commas. Nothing between two
    sounds of one word is as long as `least`, so no word is ever pulled apart."""
    commas = len(re.findall(r"[,;:](?=\s)", text))
    n = rate // 200                                # 5 ms
    if not commas or len(sound) < n * 20:
        return sound
    level = np.abs(sound[:len(sound) // n * n].astype(int)).reshape(-1, n).max(axis=1)
    quiet = np.concatenate([[False], level < 0.04 * np.percentile(level, 95), [False]])
    edges = np.flatnonzero(np.diff(quiet.astype(int)))
    gaps = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if a > 0 and b < len(level) and (b - a) * n >= least * rate]
    gaps = sorted(sorted(gaps, key=lambda g: g[0] - g[1])[:commas])
    out, at = [], 0
    for a, b in gaps:
        middle = (a + b) // 2 * n
        out += [soft_edges(sound[at:middle]), np.zeros(int(C.VOICE_COMMA_S * rate), np.int16)]
        at = middle
    return np.concatenate([*out, soft_edges(sound[at:])])


class Studio:
    """Turns sentences into sound, one at a time, on a thread of its own. Sentences that never change are kept in
    voice-cache/, so they play at once. Ones with someone's numbers in them are made fresh and never saved."""

    def __init__(self, voice):
        self.voice = voice
        self.keep = set(L.fixed())
        self.ready = {}                            # text: Future
        self.jobs = queue.PriorityQueue()
        self.lock = threading.Lock()
        self.count = 0
        threading.Thread(target=self._run, daemon=True).start()

    def path(self, text):
        return CACHE / (hashlib.sha256(f"{self.voice.name}|{text}".encode()).hexdigest()[:20] + ".wav")

    def order(self, text, soon=True):
        """A Future of (samples, rate)."""
        with self.lock:
            job = self.ready.get(text)
            if job is None or job.done() and job.exception():
                job = Future()
                if text in self.keep:
                    self.ready[text] = job
            elif job.done() or not soon:
                return job
            self.count += 1                        # asked for again but not made yet: to the front of the queue
            self.jobs.put((0 if soon else 1, self.count, text, job))
            return job

    def _run(self):
        while True:
            _, _, text, job = self.jobs.get()
            if job.done():
                continue
            try:
                job.set_result(self._make(text))
            except Exception as e:
                job.set_exception(e)

    def _make(self, text):
        path = self.path(text)
        if text in self.keep and path.exists():
            return read_wav(path)
        sound, rate = self.voice(text)
        sound = trim(sound, rate)
        if text in self.keep:
            CACHE.mkdir(exist_ok=True)
            part = path.with_suffix(f".{os.getpid()}")
            with wave.open(str(part), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(sound.tobytes())
            part.rename(path)                      # so a half-written one is never played
        return sound, rate


def prepare(report=print):
    """Make every line that never changes, and clear out sound for lines that have since been rewritten."""
    voice = open_voice()
    if voice is None:
        return
    studio = Studio(voice)
    todo = [t for t in studio.keep if not studio.path(t).exists()]
    if todo:
        report(f"Recording {len(todo)} of Renou's lines (about {len(todo)} seconds)...")
    for text in todo:
        studio.order(text).result()
    current = {studio.path(t) for t in studio.keep}
    for old in CACHE.glob("*.wav"):
        if old not in current:
            old.unlink()


class Speaker:
    """Speaks in order without holding up the camera. `speaking` is True from the moment
    say() is called until the last word is out."""

    def __init__(self):
        voice = open_voice()
        self.studio = Studio(voice) if voice else None
        self.jobs = queue.Queue()
        self.lock = threading.Lock()
        self.pending = 0
        self.generation = 0        # goes up on hush(), so queued lines are dropped
        self.now_saying, self.began, self.sentence = "", 0.0, ""
        self.recent = deque(maxlen=4)              # [sentence, when it ended]
        self.quiet_at = -1e9                       # when it was last heard. While it's speaking: not yet, so infinity
        self.loudness = remembered_loudness()
        self.out = Loudspeaker()
        if self.studio:
            if hasattr(voice, "load"):
                voice.load()                       # now rather than in the middle of an exercise
            for text in L.fixed():
                self.studio.order(text, soon=False)
        threading.Thread(target=self._run, daemon=True).start()

    @property
    def speaking(self):
        return self.pending > 0

    @property
    def line(self):
        """(what's being said, seconds into it)"""
        return (self.now_saying, time.monotonic() - self.began) if self.speaking else ("", 0.0)

    def echoes(self, phrase):
        """True if Renou has just said these words, so the mic probably heard the TV and not a person."""
        if calls_for_help(phrase):                 # never ignored. Renou itself never says only this
            return False
        # Sentence by sentence: "if turning makes you dizzy, say skip" mustn't mean that skip does nothing until the end
        now, words = time.monotonic(), re.compile(rf"\b{re.escape(phrase)}\b")
        return any(words.search(text.lower()) and now - ended < C.ECHO_S for text, ended in list(self.recent))

    def say(self, text):
        parts = L.split(text)
        sounds = [self.studio.order(p) if self.studio else None for p in parts]
        with self.lock:
            self.pending += 1
            self.jobs.put((self.generation, text, parts, sounds))

    def hush(self):
        """Stop now and forget anything queued."""
        with self.lock:
            self.generation += 1

    def change_loudness(self, by):
        """"Louder" and "quieter". It's remembered."""
        self.loudness = min(max(self.loudness + by, 0), len(C.LOUDNESS) - 1)
        try:
            LOUDNESS_FILE.parent.mkdir(exist_ok=True)
            LOUDNESS_FILE.write_text(str(self.loudness))
        except OSError as e:
            print(f"Couldn't remember how loud ({e}).")
        self.hush()
        self.say(L.LOUDNESS)

    def _run(self):
        out = self.out
        while True:
            try:
                job = self.jobs.get(timeout=C.SOUND_IDLE_S)
            except queue.Empty:
                out.close()
                continue
            try:
                self._speak(out, *job)
            finally:
                self.quiet_at = min(self.quiet_at, time.monotonic())
                with self.lock:
                    self.pending -= 1
                    if not self.pending:
                        self.sentence = ""

    def _speak(self, out, generation, text, parts, sounds):
        def wanted():
            return generation == self.generation

        if not wanted():
            return
        print(f"Renou: {text}")
        self.quiet_at = float("inf")
        self.now_saying, self.began = text, time.monotonic()
        heard = None
        out.open()
        for i, (part, sound) in enumerate(zip(parts, sounds)):
            if i:
                out.play(np.zeros(int(C.VOICE_PAUSE_S * out.RATE), np.int16), wanted)
            while sound and not sound.done() and wanted():
                time.sleep(0.01)                   # still being made
            if not wanted():
                break
            if heard:
                heard[1] = time.monotonic()
            heard = [part, float("inf")]
            self.recent.append(heard)
            self.sentence = part
            try:
                clip = sound.result()[0] if sound else None
            except Exception as e:                 # the captions carry on without it
                clip = None
                print(f"Couldn't say that ({e}).")
            out.play(np.zeros(len(part) * out.RATE // 15, np.int16) if clip is None else louder(soft_edges(clip), C.LOUDNESS[self.loudness]), wanted)
        out.finish()
        if heard:
            heard[1] = time.monotonic()


class Loudspeaker:
    """Plays sound through a stream that keeps C.SOUND_RESERVE_S of it in hand.

    sd.play() isn't used: it asks Python for the next sliver of sound more than a thousand times a second, and
    whenever the camera work or the voice model kept Python busy for longer than the speaker could wait, it crackled.
    Here the sound card empties a buffer by itself, and Python only has to top it up now and then.

    A new stream starts with a third of a second of silence, so one stays open from line to line: "Go!" mustn't be late."""
    RATE = 24000                                   # both voices
    PIECE = 240                                    # 10 ms

    def __init__(self):
        self.stream, self.size = None, 0
        self.tape = None                           # test mode: told what will be heard, and when

    def open(self):
        if self.stream:
            return
        try:
            import sounddevice as sd
            self.stream = sd.OutputStream(samplerate=self.RATE, channels=1, dtype="int16", latency=0.1)
            self.stream.start()
            # Let the silence run out. Once the free space stops growing, that's how much the buffer holds
            start = grew = time.monotonic()
            self.size = 0
            while time.monotonic() - grew < 0.2 and time.monotonic() - start < 1 or not self.size:
                if self.stream.write_available > self.size:
                    self.size, grew = self.stream.write_available, time.monotonic()
                if time.monotonic() - start > 2:
                    raise RuntimeError("the loudspeaker isn't playing")
                time.sleep(0.005)
        except Exception as e:                     # the captions carry on without it
            self.stream = None
            print(f"No sound ({e}).")

    def close(self):
        if self.stream:
            self.stream.close()
            self.stream = None

    def in_hand(self):
        """Seconds of sound the loudspeaker still has to play."""
        free = self.stream.write_available
        self.size = max(self.size, free)
        return (self.size - free) / self.RATE

    def play(self, sound, wanted):
        """Hands over all of it, or fades out if it's no longer `wanted()`. The last of it is still to be heard."""
        if self.stream is None:
            end = time.monotonic() + len(sound) / self.RATE
            while wanted() and time.monotonic() < end:
                time.sleep(0.01)
            return
        try:
            for at in range(0, len(sound), self.PIECE):
                piece = sound[at:at + self.PIECE]
                while self.in_hand() > C.SOUND_RESERVE_S:
                    time.sleep(0.005)
                if not wanted():                   # stopping dead would click
                    piece = (piece * np.linspace(1, 0, len(piece))).astype(np.int16)
                    self._write(piece)
                    return
                self._write(piece)
        except Exception as e:                     # unplugged, for one; the next line opens a new stream
            print(f"The sound stopped ({e}).")
            self.close()

    def _write(self, piece):
        if self.tape:
            self.tape(piece, time.monotonic() + self.in_hand())
        self.stream.write(piece.reshape(-1, 1))

    def finish(self):
        """Waits until everything has been heard."""
        if self.stream:
            end = time.monotonic() + self.in_hand() + 0.3
            while self.in_hand() > 0 and time.monotonic() < end:
                time.sleep(0.005)


LOUDNESS_FILE = Path(__file__).parent / C.LOUDNESS_FILE


def remembered_loudness():
    try:
        return min(max(int(LOUDNESS_FILE.read_text()), 0), len(C.LOUDNESS) - 1)
    except (OSError, ValueError):
        return C.LOUDNESS.index(1.0)


def louder(sound, by):
    """Quiet parts by this much, loud parts by less: rounded off at the top, so it never crackles."""
    if by <= 1:
        return (sound * by).astype(np.int16)
    x = sound / 32768 * by
    knee = 0.6
    over = np.abs(x) > knee
    x[over] = np.sign(x[over]) * (knee + (0.98 - knee) * np.tanh((np.abs(x[over]) - knee) / (0.98 - knee)))
    return (x * 32767).astype(np.int16)


def soft_edges(sound, fade=96):
    """4 ms of fade at each end, so that no sentence starts or ends with a tick."""
    shape = np.ones(len(sound))
    n = min(fade, len(sound) // 2)
    if n:
        shape[:n], shape[-n:] = np.linspace(0, 1, n), np.linspace(1, 0, n)
    return (sound * shape).astype(np.int16)


class Microphone:
    """The one microphone, for everyone who listens: the wake word, the commands and, in test mode, the recording. It's open
    only while someone does. They used to open it each for themselves, at different rates, and when the wake word let go of it
    the recording went silent for the rest of the session."""
    RATE, BLOCK = 48000, 3840      # 80 ms

    def __init__(self):
        self.stream, self.name = None, ""
        self.users = ()                            # functions: (sound, when its first sample was heard)
        self.lock = threading.RLock()
        self.heard_at = 0.0

    def add(self, user):
        with self.lock:
            if user not in self.users:
                if self.stream is None:
                    self._open()
                self.users = (*self.users, user)

    def remove(self, user):
        with self.lock:
            self.users = tuple(u for u in self.users if u != user)
            if not self.users:
                self._close()

    def _open(self):
        import sounddevice as sd
        stream = sd.InputStream(samplerate=self.RATE, channels=1, dtype="int16", blocksize=self.BLOCK, callback=self._on_audio)
        try:
            stream.start()
        except Exception:
            stream.close()
            raise
        self.stream, self.heard_at = stream, time.monotonic()
        try:
            self.name = sd.query_devices(stream.device)["name"]
        except Exception:                          # only for show
            self.name = ""

    def _close(self):
        stream, self.stream = self.stream, None
        if stream:
            try:
                stream.stop()
                stream.close()
            except Exception as e:                 # unplugged
                print(f"The microphone stopped early ({e}).")

    def check(self):
        """Once for every picture. Earphones that were put away leave a stream that's open and says nothing."""
        with self.lock:
            if not self.users or time.monotonic() - self.heard_at < C.MIC_DEAD_S:
                return
            print("The microphone went silent. Opening it again.")
            self._close()
            self.heard_at = time.monotonic()       # and if that doesn't work, again after as long
            try:
                self._open()
            except Exception as e:
                print(f"It couldn't be opened ({e}).")

    def _on_audio(self, data, frames, when, status):
        now, sound = time.monotonic(), data[:, 0].copy()
        self.heard_at = now
        ago = when.currentTime - when.inputBufferAdcTime
        for user in self.users:
            user(sound, now - (ago if 0 < ago < 1 else frames / self.RATE))


MIC = Microphone()


class Third:
    """48 kHz to 16 kHz, piece by piece: every third sample, after taking out what 16 kHz can't hold."""
    TAPS = 63

    def __init__(self):
        n = np.arange(self.TAPS) - self.TAPS // 2
        self.shape = np.sinc(n * 0.3) * np.hamming(self.TAPS)            # up to 7.2 kHz
        self.shape /= self.shape.sum()
        self.before = np.zeros(self.TAPS - 1)

    def __call__(self, sound):
        """`sound` is a multiple of three samples long."""
        all_ = np.concatenate([self.before, sound])
        self.before = all_[-(self.TAPS - 1):]
        return np.clip(np.convolve(all_, self.shape, "valid")[::3], -32768, 32767).astype(np.int16)


class _Ears:
    """Listens on this Mac only. Sound is looked at in memory and thrown away.
    The mic is open only between start() and stop()."""
    RATE, CHUNK = 16000, 1280      # openWakeWord wants 80 ms of 16 kHz mono

    def __init__(self):
        self.audio = queue.Queue(maxsize=50)       # (80 ms, when it ended)
        self.on = False
        threading.Thread(target=self._run, daemon=True).start()

    def start(self):
        if not self.on:
            self.reset()
            self.third = Third()
            MIC.add(self._on_audio)
            self.on = True

    def stop(self):
        if self.on:
            self.on = False
            MIC.remove(self._on_audio)
            while not self.audio.empty():
                self.audio.get_nowait()

    def _on_audio(self, sound, t):
        try:
            self.audio.put_nowait((self.third(sound), t + len(sound) / MIC.RATE))
        except queue.Full:
            pass


class WakeWord(_Ears):
    def __init__(self):
        from openwakeword.model import Model
        self.model = Model(wakeword_models=[C.WAKE_WORD], inference_framework="onnx")
        self.heard = threading.Event()
        self.score = 0.0
        self.last = 0.0
        super().__init__()

    def reset(self):
        self.model.reset()
        self.heard.clear()

    def _run(self):
        while True:
            self.score = max(self.model.predict(self.audio.get()[0]).values())
            now = time.monotonic()
            if self.score >= C.WAKE_THRESHOLD and now - self.last > C.WAKE_COOLDOWN_S:
                self.last = now
                self.heard.set()

    def take(self):
        """True once per wake word."""
        if self.heard.is_set():
            self.heard.clear()
            return True
        return False


def phrases():
    """Everything Renou can be told, in lower case."""
    return sorted({p for label, more in C.ALSO_SAY.items() for p in (label.lower(), *more)})


# One thing that was said, up to a pause. `words`: [(word, how sure it is)]. `theirs`: the ones that began after Renou had gone quiet, so
# none of those can have been the TV. `edge`: the one before them, if it was still sounding then: Renou's last word, or their first.
# What it means is worked out in `understand.py`
Said = namedtuple("Said", "words theirs edge", defaults=((),))


def calls_for_help(phrase):
    """Any of the phrases that shouldn't be missed. A false alarm only asks a question."""
    return any(phrase in (label.lower(), *C.ALSO_SAY[label]) for label in ("I need help", "My chest hurts", "I'm dizzy"))


class Commands(_Ears):
    """Hears the words Renou knows (`understand.grammar`), and only that there was something else in between."""

    def __init__(self):
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        path = Path(__file__).parent / C.COMMAND_MODEL
        if not path.exists():
            raise FileNotFoundError(f"{path.name} isn't downloaded")
        from understand import grammar
        self.recogniser = KaldiRecognizer(Model(str(path)), self.RATE, json.dumps(grammar()))
        self.recogniser.SetWords(True)
        self.fed = 0                               # samples so far: what its word times are counted in
        self.quiet_at = lambda: -1e9               # when Renou was last heard (Speaker.quiet_at). The mic hears the TV too
        self.hearing = False                       # someone is talking right now, and it isn't Renou
        self.lock = threading.Lock()
        self.found = queue.Queue()
        super().__init__()

    def reset(self):
        with self.lock:
            self.recogniser.Reset()
        self.take()

    def hear(self, sound, t=None):
        """Feed it 16 kHz mono 16-bit sound that ended at `t`. Returns what someone has just finished saying, or None."""
        sound, t = bytes(sound), time.monotonic() if t is None else t
        with self.lock:
            self.fed += len(sound) // 2
            over = self.recogniser.AcceptWaveform(sound)
            words = json.loads(self.recogniser.Result()).get("result", []) if over else []
            talking = not over and bool(set(json.loads(self.recogniser.PartialResult())["partial"].split()) - {"[unk]"})     # that may be just a noise
        began, quiet = t - self.fed / self.RATE, self.quiet_at() + C.ECHO_TAIL_S
        self.hearing = talking and t > quiet
        if not words:
            return None
        # By when they began: Renou's last word may still be sounding in the room, but nobody answers before they've heard it
        theirs = [w for w in words if began + w["start"] > quiet]
        edge = [w for w in words if began + w["start"] <= quiet < began + w["end"]][-1:]
        return Said(*([(w["word"], w["conf"]) for w in some] for some in (words, theirs, edge)))

    def _run(self):
        while True:
            said = self.hear(*self.audio.get())
            if said:
                self.found.put(said)

    def take(self):
        """What was said since the last call."""
        out = []
        while not self.found.empty():
            out.append(self.found.get_nowait())
        return out


def open_ears(kind):
    """A WakeWord or Commands, or None with a reason. The buttons always work without them."""
    try:
        return kind()
    except Exception as e:
        what = "The wake word is" if kind is WakeWord else "Voice commands are"
        print(f"{what} off ({e}). Run `python setup_models.py`, or just use the buttons.")
        return None


def test_wake():
    wake = WakeWord()
    wake.start()
    print(f'Say "{C.WAKE_PHRASE}". Ctrl+C to stop. Goal: 17 out of 20.')
    count, peak = 0, 0.0
    try:
        while True:
            time.sleep(0.05)
            peak = max(peak * 0.95, wake.score)
            print(f"\r  score {peak:.2f} {'#' * int(peak * 30):<30}", end="", flush=True)
            if wake.take():
                count += 1
                print(f"\r  heard it! ({count}){' ' * 40}")
    except KeyboardInterrupt:
        wake.stop()
        print(f"\nHeard {count} times.")


def test_commands():
    ears = Commands()
    ears.start()
    from understand import understand
    known = {p: [label, label] for label, more in C.ALSO_SAY.items() for p in (label.lower(), *more)}
    print(f"Say any of these, or something like them. Ctrl+C to stop.\n  {', '.join(phrases())}")
    try:
        while True:
            time.sleep(0.05)
            for said in ears.take():
                hit = understand(said.words, known)
                print(f"  heard: {' '.join(w for w, _ in said.words)}   {f'= {hit[0]}' if hit else '(not a command by itself)'}")
    except KeyboardInterrupt:
        ears.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Voice check")
    ap.add_argument("--say", metavar="TEXT")
    ap.add_argument("--test-wake", action="store_true")
    ap.add_argument("--test-commands", action="store_true")
    args = ap.parse_args()
    if args.say:
        s = Speaker()
        s.say(args.say)
        while s.speaking:
            time.sleep(0.05)
    elif args.test_wake:
        test_wake()
    elif args.test_commands:
        test_commands()
    else:
        ap.print_help()
