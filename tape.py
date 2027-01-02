"""Test mode (`--test`): records sessions as video, to share and to learn from. It's the team's sandbox: without `--test`
none of this runs, and with it, results are kept in here too, apart from the real ones. It records from the start; the
panel beside the TV in the prototype's window stops it and starts another.

Three things are recorded as they happen, all on one clock:
  - Renou's window with its little sounds, by the page itself (`web/tape.js`), so nothing else on this Mac can end up in it
  - the microphone, and Renou's voice straight from the program
  - the camera, as it comes in
When it stops they're put together in `recordings/MM-DD-YYYY/20.34/`, on this Mac, by the day and the time it began:
  renou.mp4        Renou's window with all the sound: the one to share
  camera.mp4       only the camera, whole, also when the TV wasn't showing it, with the same sound
  microphone.m4a   only the microphone, to try the wake word and the commands on
  body.jsonl       where the joints were, for `app.py --replay`, if it was recorded from the clock on

    python tape.py recordings/12-31-2026/20.34      put the pieces together by hand, if that went wrong
"""
import importlib.util
import json
import os
import queue
import signal
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime
from fractions import Fraction
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).parent / "recordings"
PIECES = "pieces.json"             # there until everything is put together
SCREEN, CAMERA, VOICE, MIC = "screen.mkv", "camera.mkv", "voice.pcm", "microphone.pcm"      # can all be read up to where a crash cut them off
RATE, VOICE_RATE = 48000, 24000    # the voice's is voice.Loudspeaker.RATE
ROOM = 0.12                        # how loud the microphone is while Renou talks: it hears Renou too, a moment late, and the two together sound hollow
SLACK_S = 0.05                     # sound this near to where it belongs just follows on: a correction would click
START_S = 20.0                     # the page has this long to begin...
QUIET_S = 10.0                     # ...and after this long without a word from it, it's gone
PICTURE = struct.Struct("<qII")    # before each of the camera's pictures: milliseconds, width, height
CAMERA_RATE = 3_000_000            # bits per second; the window's is in web/tape.js


class Track:
    """Sound, written down at the moment it was heard, with silence in between. Raw 16-bit mono."""

    def __init__(self, path, rate, t0):
        self.f, self.rate, self.t0, self.at = open(path, "wb"), rate, t0, 0
        self.lock = threading.Lock()

    def put(self, sound, t):
        with self.lock:
            if self.f is None:
                return
            off = round((t - self.t0) * self.rate) - self.at
            if off > SLACK_S * self.rate or off > 0 == self.at:
                self._write(np.zeros(off, np.int16))
            elif off < -SLACK_S * self.rate or off < 0 == self.at:
                sound = sound[-off:]
            self._write(sound)

    def _write(self, sound):
        self.f.write(sound.astype("<i2").tobytes())
        self.at += len(sound)

    def close(self):
        with self.lock:
            if self.f:
                self.f.close()
            self.f = None


class Film:
    """The camera's pictures, handed to a program of their own: `python tape.py --film`. So Renou never waits for them,
    and the library that makes video (av) and the one that opens the camera (cv2) stay apart. In one program they clash."""

    def __init__(self, path, t0):
        self.t0 = t0
        self.todo = queue.Queue(maxsize=60)        # it takes the other program a moment to start
        self.missed, self.problem = 0, None
        self.maker = subprocess.Popen([sys.executable, __file__, "--film", str(path)], stdin=subprocess.PIPE)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def put(self, image, t):
        try:
            self.todo.put_nowait((image, t))
        except queue.Full:
            self.missed += 1

    def _run(self):
        while (item := self.todo.get()) is not None:
            image, t = item
            if self.problem:
                continue
            try:
                self.maker.stdin.write(PICTURE.pack(round((t - self.t0) * 1000), *image.shape[1::-1]))
                self.maker.stdin.write(np.ascontiguousarray(image))
            except (OSError, ValueError) as e:     # the session, and the rest of the recording, go on
                self.problem = e
                print(f"The camera isn't being recorded any more ({e}).")

    def close(self):
        self.todo.put(None)
        self.thread.join()
        try:
            self.maker.stdin.close()
        except OSError:
            pass
        self.maker.wait()


def make_film(path, pictures):
    """The other end of Film. Ends when the pictures do, also if Renou has crashed."""
    import av
    last = -1
    with av.open(str(path), "w", format="matroska") as out:
        stream = None
        while len(head := pictures.read(PICTURE.size)) == PICTURE.size:
            ms, w, h = PICTURE.unpack(head)
            data = pictures.read(w * h * 3)
            if len(data) < w * h * 3:
                break
            if ms <= last:
                continue
            stream = stream or _camera_stream(av, out, w // 2 * 2, h // 2 * 2)
            picture = av.VideoFrame.from_ndarray(np.frombuffer(data, np.uint8).reshape(h, w, 3), format="bgr24")
            picture = picture.reformat(stream.width, stream.height, "yuv420p")
            picture.pts, picture.time_base, last = ms, Fraction(1, 1000), ms
            out.mux(stream.encode(picture))
        if stream:
            out.mux(stream.encode())


def _camera_stream(av, out, w, h):
    """On the Mac's video chip if it can, so there's more left for watching the person."""
    for name, options in (("h264_videotoolbox", {"realtime": "1"}), ("libx264", {"preset": "veryfast"})):
        try:
            test = av.CodecContext.create(name, "w")
            test.width, test.height, test.pix_fmt, test.time_base = w, h, "yuv420p", Fraction(1, 30)
            test.open()
        except Exception:
            continue
        stream = out.add_stream(name, rate=30, options=options)
        stream.width, stream.height, stream.pix_fmt = w, h, "yuv420p"
        stream.bit_rate = CAMERA_RATE
        stream.codec_context.time_base = Fraction(1, 1000)
        stream.codec_context.max_b_frames = 0
        stream.codec_context.gop_size = 60
        return stream
    raise RuntimeError("this computer can't make video")


class Tape:
    """One for the whole run. The page and Renou's voice call it from their own threads."""

    def __init__(self, mic=True, body=None, folder=None):
        self.use_mic, self.new_body = mic, body
        self.root = Path(folder or FOLDER)
        self.lock = threading.RLock()
        self.number = 0                # goes up each time it's asked for, so the page starts once for each
        self.wanted = self.on = False
        self.asked_at = self.t0 = self.heard_at = 0.0
        self.about = "Records this window, the camera and the microphone, all on this Mac." if mic else "Records this window and the camera, all on this Mac."
        self.note, self.trouble, self.mic_name = self.about, "", ""
        self.folder = self.saved = None
        self.screen = self.mic = self.voice_track = self.film = self.body = None
        self.opened = False            # the camera and the microphone too: that's done by the main loop
        self.saving = []

    # ---- asked for in Renou's window
    def toggle(self):
        self.stop() if self.wanted else self.start()

    def start(self):
        with self.lock:
            if self.wanted or self.on:
                return
            if importlib.util.find_spec("av") is None:
                self.note = "This needs one more part. Run: pip install -r requirements.txt"
                print(self.note)
                return
            self.wanted, self.asked_at = True, time.monotonic()
            self.number += 1
            self.note, self.saved = "Starting...", None

    def stop(self):
        """The page notices, sends the last of it, and then says it's done."""
        with self.lock:
            if self.wanted:
                self.wanted, self.asked_at = False, time.monotonic()
                if not self.on:
                    self.note = self.about

    def status(self):
        """For the pages."""
        with self.lock:
            s = int(time.monotonic() - self.t0) if self.on else 0
            note = self.trouble or f"{self.about}{self.mic_name}" if self.on else self.note
            return {"wanted": self.wanted, "on": self.on, "number": self.number, "s": s, "note": note,
                    "saved": bool(self.saved), "stopping": self.on and not self.wanted}

    # ---- from the page
    def take(self, what, data=b""):
        """`begin`, then `more` with a piece of video every second, then `end`. Or `failed`, and why. False = not now."""
        with self.lock:
            if what == "begin":
                return self._begin(data)
            if what == "failed":
                if self.wanted and not self.on:
                    self.wanted = False
                    self.note = f"It couldn't record this window ({data.decode(errors='replace')[:120]}). It needs Chrome or Edge."
                    print(self.note)
                return True
            if not self.on:
                return False
            self.heard_at = time.monotonic()
            if what == "more":
                try:
                    self.screen.write(data)
                    self.screen.flush()
                except OSError as e:               # a full disk, most likely
                    self.trouble = f"The window isn't being recorded any more ({e.strerror})."
                    print(self.trouble)
                    self._finish()
            elif what == "end":
                self._finish()
            return True

    def _begin(self, ago=b""):
        """`ago`: how many milliseconds ago the page began."""
        if self.on or not self.wanted:
            return False
        self.heard_at = time.monotonic()
        try:
            self.t0 = self.heard_at - min(max(float(ago or 0), 0), 5000) / 1000
        except ValueError:
            self.t0 = self.heard_at
        try:
            self.folder = new_folder(self.root, datetime.now())
            (self.folder / PIECES).write_text(json.dumps({"pid": os.getpid()}))
            self.screen = (self.folder / SCREEN).open("wb")
            self.voice_track = Track(self.folder / VOICE, VOICE_RATE, self.t0)
        except OSError as e:
            self.wanted, self.note = False, f"Couldn't make a place for the recording ({e.strerror})."
            print(self.note)
            return False
        self.on, self.opened, self.trouble = True, False, ""
        print(f"Recording: {self.folder}")
        return True

    # ---- from Renou
    def voice(self, sound, t):
        """What Renou's voice is about to play, and when it will be heard."""
        track = self.voice_track
        if track:
            track.put(sound, t)

    def _heard(self, sound, t):
        """What the microphone heard, and when."""
        track = self.mic
        if track:
            track.put(sound, t)

    def look(self, frame, t, at_clock=False):
        """Once for every picture, from the main loop. `t` is when it was taken."""
        now = time.monotonic()
        with self.lock:
            if self.wanted and not self.on and now - self.asked_at > START_S:
                self.wanted, self.note = False, "The window didn't start recording. Is it open, in Chrome or Edge?"
                print(self.note)
            if self.on and (now - self.heard_at > QUIET_S or not self.wanted and now - self.asked_at > QUIET_S / 2):
                self._finish()                     # the page was closed or got stuck: keep what there is
            if not self.on:
                return
            if not self.opened:
                self._open(at_clock)
        if frame.image is not None:
            if self.film is None:
                self.film = Film(self.folder / CAMERA, self.t0)
            self.film.put(frame.image, t)
            if self.film.problem:
                self.trouble = "The camera isn't being recorded any more."

    def _open(self, at_clock):
        self.opened = True
        if at_clock and self.new_body:             # a replay has to begin where a session does
            self.body = self.new_body(self.folder / "body.jsonl")
        if not self.use_mic:
            return
        self.mic = Track(self.folder / MIC, RATE, self.t0)
        try:
            from voice import MIC as mic           # the same one that hears the commands: two of them get in each other's way
            mic.add(self._heard)
            # Whichever the Mac has chosen. Earphones hardly hear the room, and that shouldn't come as a surprise afterwards
            self.mic_name = f" Microphone: {mic.name}."
            print(self.mic_name.strip())
        except Exception as e:
            self.trouble = "The microphone isn't being recorded: it couldn't be opened."
            print(f"{self.trouble} ({e})")

    # ---- done
    def _finish(self):
        """Close everything, and put it together on a thread of its own."""
        with self.lock:
            if not self.on:
                return
            self.on = self.wanted = False
            folder, film, body = self.folder, self.film, self.body
            tracks, screen = (self.voice_track, self.mic), self.screen
            if self.use_mic:
                from voice import MIC as mic
                mic.remove(self._heard)
            self.film = self.body = self.voice_track = self.mic = self.screen = None
            self.note = "Saving..."
            job = threading.Thread(target=self._save, args=(folder, film, body, tracks, screen, self.number, self.trouble))
            self.saving = [j for j in self.saving if j.is_alive()] + [job]
            job.start()

    def _save(self, folder, film, body, tracks, screen, number, trouble):
        for thing in filter(None, (*tracks, screen, body, film)):
            thing.close()
        if film and film.missed:
            print(f"{film.missed} of the camera's pictures aren't in the recording: this Mac was too busy.")
        try:
            _put_together_apart(folder)
            note, saved = f"{trouble} The rest is saved, in" if trouble else "Saved in", folder
            note = f"{note} recordings/{folder.relative_to(self.root)}."
        except Exception as e:
            note, saved = f"Couldn't put the video together ({e}). The pieces are in recordings/{folder.relative_to(self.root)}.", folder
        print(note)
        with self.lock:
            if number == self.number:              # not if there's already another
                self.note, self.saved = note, saved

    def show(self):
        """Opens the folder it was saved in."""
        if self.saved and sys.platform == "darwin":
            subprocess.Popen(["open", str(self.saved)])

    def close(self):
        """Renou is stopping. Waits until it's all saved."""
        self._finish()
        self.wanted = False
        if any(job.is_alive() for job in self.saving):
            print("Saving the recording. Please wait a moment.")
        for job in self.saving:
            job.join()

    def rescue(self):
        """Recordings that were cut off, because Terminal was closed for one: finish them now, on a thread."""
        def run():
            for folder in left_behind(self.root):
                try:
                    _put_together_apart(folder)
                    print(f"Finished a recording that was cut off: {folder}")
                except Exception as e:
                    print(f"Couldn't finish a recording that was cut off ({e}): {folder}")
        threading.Thread(target=run, daemon=True).start()


def _put_together_apart(folder):
    """In a program of its own, for the same reasons as Film."""
    done = subprocess.run([sys.executable, __file__, str(folder)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if done.returncode:
        raise RuntimeError((done.stderr.strip().splitlines() or ["it stopped"])[-1])


def new_folder(root, now):
    """MM-DD-YYYY/20.34. A second one in the same minute is "20.34 (2)"."""
    day, n = Path(root) / f"{now:%m-%d-%Y}", 1
    day.mkdir(parents=True, exist_ok=True)
    while True:
        folder = day / (f"{now:%H.%M}" + f" ({n})" * (n > 1))
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            n += 1


def left_behind(root):
    out = []
    for note in sorted(Path(root).glob(f"*/*/{PIECES}")):
        try:
            pid = json.loads(note.read_text())["pid"]
            os.kill(pid, 0)                        # asks if it's still running, nothing more
        except (ProcessLookupError, ValueError, KeyError):
            out.append(note.parent)
        except OSError:
            pass
    return out


# ---- Putting it together -------------------------------------------------------
def _sound(path, rate=None):
    """Pieces of sound, 48 kHz mono, from 0 seconds on without gaps. `rate` for the raw ones."""
    import av
    raw = {"format": "s16le", "options": {"sample_rate": str(rate), "ch_layout": "mono"}} if rate else {}
    if not path.exists() or path.stat().st_size < 2:
        return
    with av.open(str(path), **raw) as f:
        if not f.streams.audio:
            return
        to = av.AudioResampler(format="flt", layout="mono", rate=RATE)
        at = 0
        try:
            for frame in f.decode(audio=0):
                gap = 0 if rate or frame.time is None else round(frame.time * RATE) - at
                if gap > SLACK_S * RATE:
                    at += gap
                    yield np.zeros(gap, np.float32)
                for piece in to.resample(frame):
                    piece = piece.to_ndarray()[0]
                    at += len(piece)
                    yield piece
        except av.error.InvalidDataError:          # cut off in the middle: what came before is fine
            pass


def _under(mic, voice):
    """The microphone, turned down while Renou talks. Its voice is in the video straight from the program already."""
    step = VOICE_RATE // 100                       # 10 ms
    data = np.fromfile(voice, "<i2") if voice.exists() else np.zeros(0, "<i2")
    data = data[:len(data) // step * step].reshape(-1, step)
    talking = (np.abs(data.astype(np.int32)).max(axis=1) > 100) if len(data) else np.zeros(0, bool)
    # From a little before to 0.4 s after, for the room; and then eased in and out
    wide = np.convolve(talking, np.ones(46)) > 0 if len(talking) else talking
    wide = np.append(wide, False)
    level = np.append(np.convolve(np.pad(np.where(wide, ROOM, 1.0), 3, mode="edge"), np.ones(7) / 7, "valid"), 1.0)
    times, at = (np.arange(len(level)) - 5) * 0.01, 0
    for piece in mic:
        yield (piece * np.interp((at + np.arange(len(piece))) / RATE, times, level)).astype(np.float32)
        at += len(piece)


def _mixed(sources):
    """All of them at once, a second at a time."""
    waiting = [[s, np.zeros(0, np.float32)] for s in sources]
    while waiting:
        for one in waiting:
            pieces, n = [one[1]], len(one[1])
            while n < RATE and (piece := next(one[0], None)) is not None:
                pieces.append(piece)
                n += len(piece)
            one[1] = np.concatenate(pieces)
        n = min(max(len(rest) for _, rest in waiting), RATE)
        if not n:
            return
        out = np.zeros(n, np.float32)
        for one in waiting:
            out[:len(one[1][:n])] += one[1][:n]
            one[1] = one[1][n:]
        yield np.clip(out, -1, 1)


def _write_sound(path, pieces):
    """False if there was nothing to write."""
    import av
    at = 0
    with av.open(str(path), "w", format="mp4") as out:
        stream = out.add_stream("aac", rate=RATE, layout="mono")
        stream.bit_rate = 128_000
        for piece in pieces:
            frame = av.AudioFrame.from_ndarray(piece.reshape(1, -1), format="fltp", layout="mono")
            frame.sample_rate, frame.pts, frame.time_base = RATE, at, Fraction(1, RATE)
            at += len(piece)
            out.mux(stream.encode(frame))
        if not at:                                 # nothing at all: a file has to have something in it
            frame = av.AudioFrame.from_ndarray(np.zeros((1, 1024), np.float32), format="fltp", layout="mono")
            frame.sample_rate, frame.pts, frame.time_base = RATE, 0, Fraction(1, RATE)
            out.mux(stream.encode(frame))
        out.mux(stream.encode())
    return at > 0


def _join(picture, sound, path):
    """The picture as it is, with this sound. Nothing is made again, so it only takes a moment."""
    import av
    part = path.with_suffix(".part")
    with av.open(str(picture)) as v, av.open(str(sound)) as a, \
            av.open(str(part), "w", format="mp4", options={"movflags": "+faststart"}) as out:
        streams = [(f, f.streams.video[0] if f is v else f.streams.audio[0]) for f in (v, a)]
        made = {f: out.add_stream_from_template(s) for f, s in streams}

        def packets(f, s):
            try:
                for p in f.demux(s):
                    if p.dts is not None:
                        yield float(p.dts * p.time_base), f, p
            except av.error.InvalidDataError:      # cut off in the middle
                pass

        lines = [packets(f, s) for f, s in streams]
        heads = [next(line, None) for line in lines]
        if heads[0] is None:
            raise ValueError("there's no picture in it")
        while any(heads):
            i = min((i for i, h in enumerate(heads) if h), key=lambda i: heads[i][0])
            _, f, p = heads[i]
            p.stream = made[f]
            out.mux(p)
            heads[i] = next(lines[i], None)
    part.rename(path)


def put_together(folder):
    """The pieces become the files to keep. They're only thrown away once everything has worked."""
    folder = Path(folder)
    sound = folder / "sound.part"
    _write_sound(sound, _mixed([_sound(folder / SCREEN), _sound(folder / VOICE, VOICE_RATE), _under(_sound(folder / MIC, RATE), folder / VOICE)]))
    if (folder / MIC).exists():
        part = folder / "microphone.part"
        if _write_sound(part, _mixed([_sound(folder / MIC, RATE)])):
            part.rename(folder / "microphone.m4a")
        else:
            part.unlink()
    if (folder / CAMERA).exists():
        _join(folder / CAMERA, sound, folder / "camera.mp4")
    _join(folder / SCREEN, sound, folder / "renou.mp4")
    for piece in (sound, *(folder / name for name in (SCREEN, CAMERA, VOICE, MIC, PIECES))):
        piece.unlink(missing_ok=True)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # Ctrl+C stops Renou, and Renou waits for this
    if len(sys.argv) == 3 and sys.argv[1] == "--film":
        make_film(sys.argv[2], sys.stdin.buffer)
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        put_together(sys.argv[1])
        print("Done.")
    else:
        raise SystemExit(__doc__)
