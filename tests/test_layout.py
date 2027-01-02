"""Nothing on the TV is ever printed over anything else, or runs off an edge. Every screen of a few sessions, with things going
wrong in them, is put in a Chrome that can't be seen or heard, and the page is asked where its words and windows are."""
import inspect
import json
import random
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lines as L  # noqa: E402
from app import END, MORE, SKIP, SPACE, UNCLEAR, Session, speak  # noqa: E402
from programme import Programme  # noqa: E402
from screen import state  # noqa: E402
from sim import SimPair, SimPerson, SimVoice, clumsy_helper  # noqa: E402
from web import CHROME, WebScreen  # noqa: E402

connect = pytest.importorskip("websockets.sync.client").connect
OLD = {"legacy": True} if "legacy" in inspect.signature(connect).parameters else {}
BROWSER = next((p for p in CHROME if shutil.which(p)), None)
pytestmark = pytest.mark.skipif(not BROWSER, reason="needs Chrome")

WHERE = r"""(() => {
  const out = [], tv = document.getElementById("tv-safe").getBoundingClientRect(), scene = document.body.dataset.scene, $$ = id => document.getElementById(id);
  for (const a of document.getAnimations()) if (a.effect.target?.id === "heard") { a.pause(); a.currentTime = 800; } else try { a.finish(); } catch {}
  const box = b => [b.left, b.top, b.right, b.bottom], seen = e => e.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const over = (a, b) => Math.min(a[2], b[2]) - Math.max(a[0], b[0]) > 3 && Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > 3;
  const both = (a, b, one, two) => a.closest(one) && b.closest(two) || a.closest(two) && b.closest(one), words = [];
  for (const e of document.querySelectorAll("#tv-safe *")) if (seen(e)) for (const c of e.childNodes) if (c.nodeType === 3 && c.textContent.trim()) {
    const range = document.createRange(); range.selectNodeContents(c);
    for (const b of range.getClientRects()) if (b.width > 1) words.push([e, c.textContent.trim().slice(0, 40), box(b)]);
  }
  words.forEach(([e, text, b], i) => {
    if (b[0] < tv.left + 8 || b[2] > tv.right - 8 || b[1] < tv.top + 4 || b[3] > tv.bottom - 4) out.push(`off the screen: ${text}`);
    const w = !document.body.classList.contains("shut") && e.closest(".window, #heard"), r = w && box(w.getBoundingClientRect());
    if (w && (b[0] < r[0] - 2 || b[2] > r[2] + 2 || b[1] < r[1] - 2 || b[3] > r[3] + 2)) out.push(`out of its window: ${text}`);
    for (const [o, other, at] of words.slice(0, i)) if (over(b, at) && !both(e, o, "#count", "#count") && !both(e, o, "#heard", "#how")) out.push(`${text} / ${other}`);
  });
  const windows = ["caption", "dial", "next", "what", "panel", "heard", "helper", "rows", "who"].map($$).filter(e => seen(e) && e.offsetWidth && !e.classList.contains("aside")
    && (e.textContent.trim() || ["dial", "next"].includes(e.id)) && (!document.body.classList.contains("shut") || ["heard", "panel", "who"].includes(e.id)));
  windows.forEach((a, i) => { for (const b of windows.slice(0, i)) if (over(box(a.getBoundingClientRect()), box(b.getBoundingClientRect()))
    && !(["paused", "rest", "ask"].includes(scene) && both(a, b, "#heard", "#panel"))) out.push(`windows ${a.id} / ${b.id}`); });
  return [...new Set(out)].map(what => `${scene}: ${what}`);
})()"""


class Chrome:
    def __init__(self, url, profile):
        self.app = subprocess.Popen([BROWSER, "--headless=new", "--mute-audio", "--no-first-run", "--remote-debugging-port=0", f"--user-data-dir={profile}",
                                     "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        note = Path(profile) / "DevToolsActivePort"
        for _ in range(300):
            if note.exists() and note.read_text().strip():
                break
            time.sleep(.05)
        with urllib.request.urlopen(f"http://127.0.0.1:{note.read_text().split()[0]}/json") as r:
            page = next(t for t in json.load(r) if t["type"] == "page")
        self.line, self.n = connect(page["webSocketDebuggerUrl"], max_size=None, **OLD), 0
        self.ask("Emulation.setDeviceMetricsOverride", width=1280, height=720, deviceScaleFactor=1, mobile=False)
        self.ask("Page.navigate", url=url)

    def ask(self, what, **how):
        self.n += 1
        self.line.send(json.dumps({"id": self.n, "method": what, "params": how}))
        while (answer := json.loads(self.line.recv(timeout=20))).get("id") != self.n:
            pass
        return answer.get("result", answer)

    def run(self, script):
        answer = self.ask("Runtime.evaluate", expression=script, returnByValue=True, awaitPromise=True)
        return None if "exceptionDetails" in answer else answer["result"].get("value")

    def close(self):
        self.line.close()
        self.app.terminate()
        self.app.wait(10)


def screens(seed, program, helper=False, setup=False, **person):
    """Each different screen of a session where now and then any button is pressed, and something isn't understood."""
    dice, voice, found, keys, count = random.Random(seed), SimVoice(), {}, [SPACE], 0
    who = SimPair(clumsy_helper(), **person) if helper else SimPerson(**person)
    session = Session(program=program, programme=Programme(), new=True, unwell="fall" if seed % 2 else None)
    if setup:
        session.begin_setup()
    while not (session.sessions_done or session.setups_done):
        frame = who.read(session)
        voice.now = frame.t
        said = session.update(frame, voice.speaking, keys)
        speak(voice, session, said)
        missed = any(line.startswith(L.UNCLEAR) for line in said)
        count += missed
        s = state(frame, session, voice, commanding=True, listening=True, last=(count, UNCLEAR if missed else "", "I didn't catch that" if missed else ""))
        found.setdefault(json.dumps([s[k] for k in ("scene", "step", "caption", "title", "hint", "small", "unit", "covered")] + [s.get("picked"), missed, len(s["big"])]), s)
        asking = session.step.phase == "running" and session.step.name in ("who", "support", "doctor", "seated", "where", *(f"health{i}" for i in range(1, 9)))
        keys = [UNCLEAR if dice.random() < .3 else MORE if helper and session.step.name != "where" else SPACE] if asking and dice.random() < .03 else []
        if not asking and dice.random() < .002:
            keys = [dice.choice([SPACE, SKIP, MORE, UNCLEAR] + [END] * (session.step.name == "rest"))]
        assert frame.t < 2400, (session.step.name, session.paused)
    return list(found.values())


@pytest.mark.parametrize("how", [
    dict(seed=2, program=None), dict(seed=3, program="checkup", helper=True, balance_break=(0, 6)), dict(seed=4, program="no_chair", legs_visible=False),
    dict(seed=5, program=None, scare=("heel_raise", 3, "stumble")), dict(seed=6, program=None, setup=True, picture=(.3, 1))], ids=["everyday", "check-up", "no chair", "stumble", "set-up"])
def test_nothing_is_over_anything_else(how, tmp_path):
    todo, room, wrong = screens(**how), np.full((720, 1280, 3), 160, np.uint8), {}
    web = WebScreen(open_window=False)
    web.show(todo[0])
    chrome = Chrome(web.url, tmp_path)
    try:
        for i, s in enumerate(todo):
            s["t"] = i + .5
            for _ in range(500):
                web.show(s, room if s["kp"] else None)
                if chrome.run(f"S && S.t === {s['t']}"):
                    break
                time.sleep(.02)
            else:
                raise AssertionError("the page isn't showing anything")
            chrome.run("new Promise(go => requestAnimationFrame(() => requestAnimationFrame(go)))")
            for what in chrome.run(WHERE):
                wrong.setdefault(what, s["caption"])
    finally:
        chrome.close()
        web.close()
    assert len(todo) > 25 and not wrong, wrong
