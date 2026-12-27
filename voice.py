"""Renou's voice (macOS `say`, in the background) and ears: openWakeWord for the wake word, then
Vosk for a short list of commands. Both run on this Mac and keep no sound.

    python voice.py --say "Hello"
    python voice.py --test-wake
    python voice.py --test-commands
"""
import argparse
import json
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from collections import deque
from pathlib import Path

import numpy as np

import config as C


# Cues that start a clock. `say` takes about a second to get going, which would add to
# every Up and Go time, so these are turned into sound once and then played instantly.
INSTANT = ("Go!", "Hold.")


def say_command(text, *extra):
    voice = ["-v", C.SAY_VOICE] if C.SAY_VOICE else []
    return ["say", "-r", str(C.SAY_RATE), *voice, *extra, "--", text]


class Speaker:
    """Speaks in order without holding up the camera. `speaking` is True from the moment
    say() is called until the last word is out."""

    def __init__(self):
        self.has_say = shutil.which("say") is not None
        self.jobs = queue.Queue()
        self.lock = threading.Lock()
        self.pending = 0
        self.generation = 0        # goes up on hush(), so queued lines are dropped
        self.proc = None
        self.now_saying, self.began = "", 0.0
        self.recent = deque(maxlen=3)              # [line, when it ended]
        self.clips = self._make_clips() if self.has_say else {}
        threading.Thread(target=self._run, daemon=True).start()

    @staticmethod
    def _make_clips():
        """{text: (samples, rate)}. Anything that fails just falls back to `say`."""
        clips = {}
        try:
            import sounddevice  # noqa: F401  (needed to play them)
            with tempfile.TemporaryDirectory() as folder:
                for text in INSTANT:
                    path = Path(folder) / "cue.wav"
                    subprocess.run(say_command(text, "-o", str(path), "--data-format=LEI16@44100"),
                                   check=True, timeout=10)
                    with wave.open(str(path)) as w:
                        clips[text] = np.frombuffer(w.readframes(w.getnframes()), np.int16), w.getframerate()
        except Exception as e:
            print(f"Timed cues will start late ({e}).")
        return clips

    @property
    def speaking(self):
        return self.pending > 0

    @property
    def line(self):
        """(what's being said, seconds into it)"""
        return (self.now_saying, time.monotonic() - self.began) if self.speaking else ("", 0.0)

    def echoes(self, phrase):
        """True if Renou has just said these words, so the mic probably heard the TV and not a person."""
        now = time.monotonic()
        return any(phrase in text.lower() and now - ended < C.ECHO_S for text, ended in list(self.recent))

    def say(self, text):
        with self.lock:
            self.pending += 1
            self.jobs.put((self.generation, text))

    def hush(self):
        """Stop now and forget anything queued."""
        with self.lock:
            self.generation += 1
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
            if self.clips:
                import sounddevice as sd
                sd.stop()

    def _run(self):
        while True:
            generation, text = self.jobs.get()
            try:
                self._speak(generation, text)
            finally:
                with self.lock:
                    self.pending -= 1

    def _speak(self, generation, text):
        with self.lock:
            if generation != self.generation:
                return
            print(f"Renou: {text}")
            self.now_saying, self.began = text, time.monotonic()
            self.recent.append([text, float("inf")])
            clip = self.clips.get(text)
            if clip:
                import sounddevice as sd
                sd.play(*clip, latency="low")
            elif self.has_say:
                self.proc = subprocess.Popen(say_command(text))
        if clip:
            sd.wait()
        elif self.has_say:
            self.proc.wait()
        else:
            time.sleep(len(text) / 15)
        self.recent[-1][1] = time.monotonic()


class _Ears:
    """Listens on this Mac only. Sound is looked at in memory and thrown away.
    The mic is open only between start() and stop()."""
    RATE, CHUNK = 16000, 1280      # openWakeWord wants 80 ms of 16 kHz mono

    def __init__(self):
        self.audio = queue.Queue(maxsize=50)
        self.stream = None
        threading.Thread(target=self._run, daemon=True).start()

    def start(self):
        if self.stream is None:
            import sounddevice as sd
            self.reset()
            self.stream = sd.InputStream(samplerate=self.RATE, channels=1, dtype="int16",
                                         blocksize=self.CHUNK, callback=self._on_audio)
            self.stream.start()

    def stop(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None
            while not self.audio.empty():
                self.audio.get_nowait()

    def _on_audio(self, data, frames, when, status):
        try:
            self.audio.put_nowait(data[:, 0].copy())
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
            self.score = max(self.model.predict(self.audio.get()).values())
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


class Commands(_Ears):
    """Hears a short list of commands and nothing else. A command only counts when it's the whole of what
    was said: "skip" works, "we could skip lunch" doesn't."""

    def __init__(self):
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        path = Path(__file__).parent / C.COMMAND_MODEL
        if not path.exists():
            raise FileNotFoundError(f"{path.name} isn't downloaded")
        self.known = set(phrases())
        self.recogniser = KaldiRecognizer(Model(str(path)), self.RATE, json.dumps([*self.known, "[unk]"]))
        self.recogniser.SetWords(True)
        self.lock = threading.Lock()
        self.found = queue.Queue()
        super().__init__()

    def reset(self):
        with self.lock:
            self.recogniser.Reset()
        self.take()

    def hear(self, sound):
        """Feed it 16 kHz mono 16-bit sound. Returns the command that just ended, or None."""
        with self.lock:
            if not self.recogniser.AcceptWaveform(bytes(sound)):
                return None
            out = json.loads(self.recogniser.Result())
        sure = min((w["conf"] for w in out.get("result", [])), default=0)
        return out["text"] if out["text"] in self.known and sure >= C.COMMAND_CONFIDENCE else None

    def _run(self):
        while True:
            phrase = self.hear(self.audio.get())
            if phrase:
                self.found.put(phrase)

    def take(self):
        """Commands heard since the last call."""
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
    print(f"Say any of these. Ctrl+C to stop.\n  {', '.join(phrases())}")
    try:
        while True:
            time.sleep(0.05)
            for phrase in ears.take():
                print(f"  heard: {phrase}")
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
