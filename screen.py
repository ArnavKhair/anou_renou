"""Turns the session into one plain dictionary per frame: everything the screen needs and
nothing about how it's drawn. The pages in `web/` draw it: `index.html` is the TV, `room.html` is Renou."""
import config as C
import exercises
import lines as L

CARDS = {"who": ("Just me", "Someone's with me"), "support": ("With my chair", "Without it")}
SETUP = ("meet", "sit", "stand", "face")


def scene(session, speaking):
    """Which of the few screens this is. The page picks its colours and layout from it."""
    step = session.step
    if session.paused:
        return "paused"
    if step.name in ("who", "support"):
        return "who"                           # the two questions look the same: a card for each answer
    if step.name in SETUP:
        return "setup"
    if step.name not in exercises.ALL:
        return step.name                       # idle, uncover, rest, results, cover
    if step.phase in ("intro", "listen"):
        return "learn" if speaking or step.phase == "intro" else "place"
    return {"ready": "ready", "running": "go", "ask": "ask", "answered": "ask", "outro": "done"}[step.phase]


def sentence(text, age):
    """The sentence being said `age` seconds into a line, for a voice that can't say so itself."""
    parts = L.split(text)
    said = age * 15                # characters
    for part in parts:
        said -= len(part) + 1
        if said < 0:
            return part.strip()
    return parts[-1].strip()


def rail(session):
    """[[title, "done" | "skipped" | "now" | "next"]] for the exercises."""
    out = []
    for i, cls in enumerate(session.plan):
        if cls.name not in exercises.ALL:
            continue
        if cls.name in session.results:
            state = "done" if session.results[cls.name] else "skipped"
        else:
            state = "now" if i == session.i else "next"
        out.append([cls.title, state])
    return out


def caption(session, name, saying):
    """The one instruction on screen."""
    step = session.step
    if name == "done":
        return step.hud.caption
    if name in ("who", "learn", "ask", "uncover", "cover", "results") and saying:
        return saying
    if name == "learn":                        # the instant before the voice starts
        return sentence(step.hud.caption, 0)
    if name == "results":
        return ""
    if name == "place":                        # the talking is over: either fix something or hold on
        return step.hud.hint or L.STAY
    if name == "paused" and session.paused == "helper":
        return L.TROUBLE_NOW[session.trouble]
    if name == "ready":
        return "Ready?"
    if name == "go" and step.hud.caption == step.intro:      # the first instant, before the exercise has its say
        return "Go!" if step.go else "Ready?"
    return step.hud.caption


def buttons(session, name):
    """What can be done right now: (Renou's big button, the rest), each [label, key].
    The label is what's written on the TV, what to say out loud, and, for the small ones, what's
    printed on the button. "Foot moved" has none: the helper is beside the person, not at Renou."""
    small = []
    if name == "idle":
        return ["Start", "space"], small
    if name == "who":
        if session.step.phase != "running":
            return None, small
        big, other = CARDS[session.step.name]
        return [big, "space"], [[other, "more"], ["Finish", "end"]]
    if name == "uncover":
        return None, [["Finish", "end"]]
    if name in ("cover", "done"):
        return None, small
    if name == "results":
        return ["Done", "space"], small
    if name == "ask":                          # another minute? Skip is the way to say no
        return ["Keep going", "space"], [["That's enough", "skip"], ["Finish", "end"]]
    if name == "rest":
        return ["Start now", "space"], [["More rest", "more"], ["Finish", "end"]]
    if name == "go" and session.step.name == "balance" and session.step.sub == "hold" and not session.cal.alone:
        small.append(["Foot moved", "foot"])
    small += [["Skip", "skip"]] * session.can_skip + [["Finish", "end"]]
    return ["Carry on" if name == "paused" else "Pause", "space"], small


def commands(session, speaking):
    """{what someone might say: [label, key]}, only for what can be done right now. So a second
    "pause" while paused does nothing, although the big button would carry on."""
    name = scene(session, speaking)
    if name == "idle":
        return {C.WAKE_PHRASE.lower(): [C.WAKE_PHRASE, "wake"]}
    big, small = buttons(session, name)
    return {phrase: [label, key] for label, key in ([big] if big else []) + small
            for phrase in (label.lower(), *C.ALSO_SAY[label])}


def joints(kp):
    return None if kp is None else [[round(float(v), 4) for v in p] for p in kp]


def state(frame, session, voice, sim=False, listening=False, commanding=False, last=(0, "", "")):
    """`listening`: the wake word works. `commanding`: spoken commands work.
    `last`: (how many so far, key, words) for the last button or command, so the screens can react."""
    speaking = voice.speaking
    saying = getattr(voice, "sentence", None) or sentence(*voice.line)
    name, step, hud = scene(session, speaking), session.step, session.step.hud
    big, small = buttons(session, name)
    hint = hud.hint
    # Until they've met, Renou doesn't know whose body it would be drawing
    showing = session.in_exercise and not frame.covered and step.name != "meet"
    out = {
        "scene": name, "step": step.name, "title": step.title,
        "t": frame.t, "sim": sim, "listening": listening, "speaking": speaking,
        "covered": bool(frame.covered), "why_paused": session.paused,
        "caption": caption(session, name, saying), "alone": session.cal.alone, "hold": session.cal.hold, "chair": session.cal.chair,
        "assisted": bool(getattr(step, "assisted", False)),
        "hint": "" if name == "place" or hud.clock else hint,
        "big": hud.big, "unit": hud.unit, "about": hud.about, "clock": hud.clock,
        "progress": hud.progress, "live": hud.live, "legs": hud.legs,
        "guide_y": hud.guide_y, "rail": rail(session),
        "button": big, "small": small, "commanding": commanding, "last": last,
        "mirror": C.MIRROR, "aspect": round(frame.aspect, 4),
        "kp": joints(frame.kp) if showing else None, "other": joints(frame.other) if showing else None,
        "touch": [round(float(v), 4) for v in frame.touch] if showing and frame.touch else None,
    }
    if name == "who":
        out["cards"], out["picked"] = CARDS[step.name], {None: None, True: 0, False: 1}[step.first]
    if name == "rest":
        out["next"] = step.upcoming.name
    if name == "idle":
        out["wake"] = C.WAKE_PHRASE if listening else ""
    if name == "results":
        out["rows"] = [[*row, trend] for row, trend in zip(session.rows, session.trends)]
    if name == "go" and step.t0 is not None:
        out["since_go"] = round(frame.t - step.t0, 2)
    return out
