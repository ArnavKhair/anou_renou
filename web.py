"""Shows Renou's screens in browser pages, served from this computer to this computer only.

`index.html` is what the TV shows, and has nothing to click. `room.html` is the prototype: that TV on
a wall, with Renou and its buttons in front of it. `room.html#buttons` is Renou alone, for when a real
TV is connected.

The TV gets one stream: for each frame, the state from `screen.py` and the camera picture it
belongs to, so the overlay never lags behind the video. Pictures are held in memory until the
next one replaces them and are never written anywhere, except in test mode (`tape.py`).

The camera picture is private, so the server only answers on 127.0.0.1 and only under a random
address made up for each run. Other web pages can't guess it."""
import ctypes
import json
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import config as C
from voice import phrases

PAGES = Path(__file__).parent / "web"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
KEYS = {"space", "skip", "end", "foot", "helped", "more", "quit", "next", "tape", "folder"}
CHROME = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
          "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
          "chromium", "chromium-browser", "google-chrome")
TAPE_MAX = 64 << 20              # the largest piece of a recording it takes at once
GONE_S = 6.0                       # page closed this long = stop, so the camera isn't left on


class _Rect(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("x", "y", "w", "h")]


def second_display():
    """(x, y) of a connected TV or monitor that isn't the main display, or None. A mirrored one doesn't count."""
    if sys.platform != "darwin":
        return None
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGDisplayBounds.restype, cg.CGDisplayBounds.argtypes = _Rect, [ctypes.c_uint32]
    ids, n = (ctypes.c_uint32 * 8)(), ctypes.c_uint32()
    if cg.CGGetActiveDisplayList(8, ids, ctypes.byref(n)):
        return None
    other = next((d for d in ids[:n.value] if d != cg.CGMainDisplayID()), None)
    if other is None:
        return None
    at = cg.CGDisplayBounds(other)
    return int(at.x), int(at.y)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64        # the TV and the buttons load together; the default 5 turned some files away


class WebScreen:
    def __init__(self, port=0, open_window=True, tv=False, test=False):
        self.token = secrets.token_urlsafe(16)
        self.new = threading.Condition()
        self.packet, self.words, self.seq = b"", b"", 0
        self.keys, self.said, self.lock = [], [], threading.Lock()
        self.viewers, self.seen_at = 0, None
        self.browsers, self.profiles = [], []
        self.closing = False
        self.tape = None               # test mode only: the tape.Tape that records this
        self.test = test
        screen = self

        class Handler(_Handler):
            owner = screen

        self.server = _Server(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/{self.token}/"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        if not open_window:
            return
        where = second_display() if tv else None
        if tv and where is None:
            print("No second display found, so the TV is shown in a window. Connect the TV, choose Extended "
                  "Display rather than mirroring in System Settings > Displays, and start again.")
        if where:
            self._open("", f"--window-position={where[0]},{where[1]}", "--start-fullscreen")
            self._open("room.html#buttons", "--window-size=1100,720")
        else:
            self._open("room.html", "--window-size=1440,930")

    def _open(self, page, *extra):
        """A window of its own, with no tabs or address bar, if there's a Chrome to do it."""
        path = next((p for p in CHROME if shutil.which(p)), None)
        if path is None:
            webbrowser.open(self.url + page)
            return
        # A profile each, or the second window would open inside the first one's Chrome and ignore its position
        self.profiles.append(tempfile.mkdtemp(prefix="renou-window-"))
        self.browsers.append(subprocess.Popen(
            [path, f"--app={self.url}{page}", f"--user-data-dir={self.profiles[-1]}", *extra,
             "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-background-networking",
             "--disable-features=Translate", "--autoplay-policy=no-user-gesture-required",
             *["--auto-accept-this-tab-capture"] * self.test],        # its window may record itself, and nothing else,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    def show(self, state, image=None):
        """Replaces what's on screen. A slow page skips frames instead of falling behind."""
        picture = b""
        if image is not None:
            import cv2
            h, w = image.shape[:2]
            if w > C.SCREEN_VIDEO_W:
                image = cv2.resize(image, (C.SCREEN_VIDEO_W, round(h * C.SCREEN_VIDEO_W / w)),
                                   interpolation=cv2.INTER_AREA)
            picture = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()
        words = json.dumps(state, separators=(",", ":"), default=lambda v: v.item()).encode()
        with self.new:
            self.packet = struct.pack("<II", len(words), len(picture)) + words + picture
            self.words = struct.pack("<II", len(words), 0) + words
            self.seq += 1
            self.new.notify_all()

    def take_keys(self):
        with self.lock:
            out, self.keys = self.keys, []
        return out

    def take_said(self):
        """Commands clicked in the prototype, standing in for saying them."""
        with self.lock:
            out, self.said = self.said, []
        return out

    @property
    def closed(self):
        if any(b.poll() is not None for b in self.browsers):
            return True
        return self.seen_at is not None and self.viewers == 0 and time.monotonic() - self.seen_at > GONE_S

    def close(self):
        self.closing = True
        with self.new:
            self.new.notify_all()
        self.server.shutdown()
        self.server.server_close()
        for browser in self.browsers:
            browser.terminate()
        for browser in self.browsers:
            try:
                browser.wait(5)
            except subprocess.TimeoutExpired:
                browser.kill()
        for profile in self.profiles:
            shutil.rmtree(profile, ignore_errors=True)


class _Handler(BaseHTTPRequestHandler):
    owner = None

    def log_message(self, *args):
        pass

    def _path(self):
        """What's asked for, or None (and a 404) without the right secret address."""
        parts = self.path.split("?")[0].split("/", 2)
        if len(parts) == 3 and secrets.compare_digest(parts[1].encode(), self.owner.token.encode()):
            return parts[2] or "index.html"
        self.send_error(404)
        return None

    def _head(self, kind, length=None):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob: data:; frame-ancestors 'self'")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def do_GET(self):
        path = self._path()
        if path is None:
            return
        if path in ("stream", "words"):        # Renou's buttons only need the words, never the picture
            self._stream(path)
            return
        file = PAGES / path
        if "/" in path or file.suffix not in TYPES or not file.is_file():
            self.send_error(404)
            return
        data = file.read_bytes()
        self._head(TYPES[file.suffix] + "; charset=utf-8", len(data))
        self.wfile.write(data)

    def _stream(self, what):
        o = self.owner
        self._head("application/octet-stream")
        with o.lock:
            o.viewers += 1
            o.seen_at = time.monotonic()
        last = 0
        try:
            while not o.closing:
                with o.new:
                    o.new.wait_for(lambda: o.seq != last or o.closing, timeout=1)
                    if o.seq == last:
                        continue
                    packet, last = o.packet if what == "stream" else o.words, o.seq
                self.wfile.write(packet)
        except OSError:                # the page was closed or reloaded
            pass
        finally:
            with o.lock:
                o.viewers -= 1
                o.seen_at = time.monotonic()
        self.close_connection = True

    def do_POST(self):
        path = self._path()
        if path is None:
            return
        kind, _, what = path.partition("/")
        what = unquote(what)
        if kind == "tape" and self.owner.tape and what in ("begin", "more", "end", "failed"):
            size = int(self.headers.get("Content-Length") or 0)
            if 0 <= size <= TAPE_MAX and self.owner.tape.take(what, self.rfile.read(size)):
                self._head("text/plain", 0)
            else:
                self.send_error(409)
            return
        if kind == "key" and what in KEYS:
            box = "keys"
        elif kind == "said" and what in (C.WAKE_PHRASE.lower(), *phrases()):
            box = "said"
        else:
            self.send_error(404)
            return
        with self.owner.lock:
            getattr(self.owner, box).append(what)
        self._head("text/plain", 0)
