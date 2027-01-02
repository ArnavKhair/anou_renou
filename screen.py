"""Turns the session into one plain dictionary per frame: everything the screen needs and
nothing about how it's drawn. The pages in `web/` draw it: `index.html` is the TV, `room.html` is Renou."""
from datetime import date

import config as C
import exercises
import lines as L

CARDS = {"who": ("Just me", "Someone's with me"), "support": ("With my chair", "Without it"), "seated": ("Stay seated", "I'll try again"),
         "doctor": ("I've told them", "Not yet"), **{f"health{i + 1}": ("Yes", "No") for i in range(len(L.HEALTH))}}
SWITCH = {"With my chair": "chair", "Without it": "free"}
SETUP = ("meet", "sit", "stand", "face")
FIT = ("fit_stand", "fit_arms", "fit_sit", "fit_voice")
CHECKS = {"ok": ("I'm all right", "I need help"), "fell": ("I fell", "I didn't fall"), "breath": ("It's easier", "Not yet")}
ASKED = {"ok": L.ALL_RIGHT, "fell": L.DID_FALL, "breath": L.BREATH_BACK}
GREETING = {*L.split(L.FIRST_TIME), *L.split(L.DOCTOR_FIRST)}
MAYBE = {"yes", "yes please", "yeah", "yep", "yes i would", "okay", "sure", "no", "nope", "no thanks", "no thank you", "hold on"}


def scene(session, speaking):
    """Which of the few screens this is. The page picks its colours and layout from it."""
    step = session.step
    if session.paused in ("check", "help"):
        return session.paused                  # "are you all right?", and what to do if not
    if session.paused:
        return "paused"
    if step.name.startswith("health"):
        return "health"
    if step.name in CARDS:
        return "who"                           # these questions look the same: a card for each answer
    if step.name in SETUP:
        return "setup"
    if step.name in FIT:
        return "fit"
    if step.name not in exercises.ALL:
        return step.name                       # idle, where, rest, results, goodbye
    if step.phase in ("intro", "listen"):
        return "learn" if speaking or step.phase == "intro" else "place"
    return {"ready": "ready", "running": "go", "ask": "ask", "answered": "ask", "outro": "done"}[step.phase]


def sentence(text, age):
    """The sentence being said `age` seconds into a line, for a voice that can't say so itself."""
    parts = L.split(text)
    said = age * C.SIM_VOICE_RATE  # characters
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
            r = session.results[cls.name]
            state = "skipped" if not r else "part" if r.get("unfinished") else "done"
        else:
            state = "now" if i == session.i else "next"
        out.append([cls.title, state])
    return out


def caption(session, name, saying):
    """The one instruction on screen."""
    step = session.step
    if name == "done":
        return saying or step.hud.caption
    if name == "check":
        return ASKED[session.check["kind"]]
    if name == "help":
        return " ".join(session.help_now)
    if name == "health":                       # the question stays while it's being asked, and then what to do about it takes its place
        return saying if saying and step.phase in ("answered", "outro") else step.hud.caption
    if name in ("setup", "fit", "rest", "paused") and saying:                # everything that's said can be read
        return saying
    if name == "fit":
        return step.hud.hint or step.hud.caption
    if name in ("who", "learn", "ask", "goodbye", "where") and saying:
        return saying
    if name == "learn":                        # the instant before the voice starts
        return sentence(step.hud.caption, 0)
    if name == "results":
        return ""
    if name == "where":
        return "Say “done” when I’m in place." if session.hears else "Press the big button when I’m in place."
    if name == "place":                        # the talking is over: either fix something or hold on
        return step.hud.hint or L.STAY
    if name == "paused":
        if session.paused == "helper":
            return L.TROUBLE_NOW[session.trouble]
        if session.finishing:
            return L.unless_heard(L.FINISH_NOW, session.hears)
        if session.letting_go:
            return L.LET_GO_NOW
        if session.leave:
            return "Take your time. We'll leave that one, and go on."
        if session.paused == "covered":
            return L.SHUT
        n = step.reps() if getattr(step, "keeps_count", False) and step.banked else 0
        after = f"We'll carry on from {n}." if n else "We'll pick up where we were." if step.banked or step.name == "rest" else "We'll start this one again."
        return "Take your time. " + after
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
        return ["Start", "space"], [["Set up", "more"]]
    if name == "check":
        big, other = CHECKS[session.check["kind"]]
        return [big, "space"], [[other, "more"], ["Finish", "end"]]
    if name == "help":
        return ["I'm all right", "space"], [["Finish", "end"]]
    if name == "where":
        return ["Done", "space"], [["Finish", "end"]]
    if name in ("who", "health"):
        if session.step.phase != "running":
            return None, [["Finish", "end"]]
        big, other = CARDS[session.step.name]
        return [big, "space"], [[other, "more"], ["Finish", "end"]]
    if name == "goodbye":
        return ["Done", "space"], small
    if name == "results":
        step = session.step
        return ["Done", "space"], [["Go back" if step.sending else "Send", "more"]] * bool(step.square and step.phase == "running")
    help_ = [["I need help", "more"]] * session.offers_help
    if name == "ask":                          # another go, or another minute? Skip is the way to say no
        yes, no = session.step.choices
        return [yes, "space"], [[no, "skip"], *help_, ["Finish", "end"]]
    if name == "done":
        return ["Pause", "space"], [*(help_ or [["Help", "more"]]), ["Finish", "end"]]
    if session.finishing:
        return ["Carry on", "space"], [["Finish", "end"]]
    if session.letting_go:
        return ["With my chair", "space"], [["Without it", "more"], ["Finish", "end"]]
    if session.paused == "covered":            # nothing to press: it goes on by itself once it can see
        return None, [["I need help", "more"], ["Finish", "end"]]
    chair = [CARDS["support"][session.cal.hold]] if session.can_switch else []         # the other way from how it is now
    if name == "rest":                         # Skip has nothing else to do here
        return ["Start now", "space"], [*[[c, "free" if session.cal.hold else "skip"] for c in chair], ["More rest", "more"], ["Finish", "end"]]
    if name == "go" and session.step.name == "balance" and session.step.sub == "hold" and not session.cal.alone:
        small.append(["Foot moved", "foot"])
    if name == "paused":                       # the chair is only said here: the buttons are taken
        small += [[c, SWITCH[c]] for c in chair]
    small += [["I need help" if name == "paused" else "Help", "more"]]
    small += [["Skip", "skip"]] * session.can_skip + [["Finish", "end"]]
    return ["Carry on" if name == "paused" else "Pause", "space"], small


def commands(session, speaking):
    """{what someone might say: [label, key]}, only for what can be done right now. So a second
    "pause" while paused does nothing, although the big button would carry on."""
    name = scene(session, speaking)
    if name == "idle":
        return {C.WAKE_PHRASE.lower(): [C.WAKE_PHRASE, "wake"]}
    big, small = buttons(session, name)
    now = [*([big] if big else []), *small]
    if not any(label == "I need help" for label, _ in now):
        now.append(["I need help", "help"])    # can be said at any time, whether or not the TV is offering it
    now += [["My chest hurts", "chest"], ["I'm dizzy", "dizzy"], ["It hurts", "hurts"], ["I'm out of breath", "breath"], ["Say that again", "repeat"], ["What can I say", "options"], ["Louder", "louder"], ["Quieter", "quieter"]]
    out = {}
    for label, key in now:
        if label == "Help":                    # what the button says while they're moving. Said out loud, it gets help at once
            continue
        for phrase in (label.lower(), *C.ALSO_SAY[label]):
            if label in SWITCH and name != "who" and phrase in MAYBE:
                continue               # "no, thanks" in a rest is about sitting down, and not about their chair
            out.setdefault(phrase, [label, key])
    if name == "check" and session.check["kind"] == "ok":
        out["no"] = out["nope"] = ["I need help", "more"]
    if session.finishing or session.letting_go:            # neither is a yes-or-no question, so it's said again
        out["yes"] = out["yeah"] = out["yep"] = out["no"] = out["nope"] = ["Say that again", "repeat"]
    if session.step.name == "who" and not session.paused:  # the first thing after the wake word, so nobody has to find a button for it
        out.update({phrase: ["Set up", "setup"] for phrase in C.ALSO_SAY["Set up"]})
    if name in ("goodbye", "results"):
        out["finish"] = ["Done", "space"]
    if session.step.name == "fit_voice" and not session.paused:
        out["stop"] = ["Stop", "heard"]
    # "If you say stop, I'll stop" is true everywhere, whatever the buttons mean at the time
    if name == "rest":
        out["stop"] = out["pause"] = ["Pause", "pause"]
    elif name == "paused":
        out["stop"] = ["Say that again", "repeat"]           # it has stopped, and says what's next
    elif name in ("goodbye", "results"):
        out["stop"] = ["Done", "space"]
    elif session.step.name != "fit_voice" and "stop" not in out and (name in ("who", "health") or any(key == "end" for _, key in small)):
        out["stop"] = ["Finish", "end"]
    return out


def under_the_clock(session, today=None):
    """The day they planned, kept in mind for them. A missed one isn't mentioned."""
    if session.asked_plus:
        return L.PLUS_AT_CLOCK_NOW
    if session.unwell:
        return L.DOCTOR_ASK[session.unwell]
    left = (session.planned - (today or date.today())).days if session.planned else None
    return L.ANY_DAY if left is None else L.TODAY if left == 0 else L.READY_WHEN_YOU_ARE if left < 0 else f"Next time: {L.DAYS[session.planned.weekday()]}."


def joints(kp):
    return None if kp is None else [[round(float(v), 4) for v in p] for p in kp]


def state(frame, session, voice, sim=False, listening=False, commanding=False, last=(0, "", ""), tape=None, hearing=False):
    """`listening`: the wake word works. `commanding`: spoken commands work. `hearing`: someone is talking right now.
    `last`: (how many so far, key, words) for the last button or command, so the screens can react.
    `tape`: the test mode's recording, from `Tape.status()`."""
    speaking = voice.speaking
    saying = getattr(voice, "sentence", None) or sentence(*voice.line)
    name, step, hud = scene(session, speaking), session.step, session.step.hud
    big, small = buttons(session, name)
    # Everything that matters is written as well as said, such as what's kept about a helping hand
    hint = saying if name == "setup" and saying else hud.hint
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
        "button": big, "small": small, "commanding": commanding, "hearing": hearing, "last": last,
        "mirror": C.MIRROR, "aspect": round(frame.aspect, 4),
        "kp": joints(frame.kp) if showing else None, "other": joints(frame.other) if showing else None,
        "touch": [round(float(v), 4) for v in frame.touch] if showing and frame.touch else None,
    }
    if tape is not None:
        out["tape"] = tape
    if name == "who":
        out["cards"], out["picked"] = CARDS[step.name], {None: None, True: 0, False: 1}[step.first]
        out["about_cards"] = [f"{len(C.SESSIONS[p])} exercises|about {session.minutes(p)} minutes"
                              for p in ("supported", "confident")] if step.name == "support" else ["", ""]
    # The coach only moves while there's something to copy. Waiting for "Go!" it shows how to start, and
    # during set-up how to stay, so nobody starts because the coach did
    out["pose"] = "start" if name == "place" or getattr(step, "sub", "") == "rest" and name == "go" else "end" if name == "setup" and hint == L.STAY else ""
    if name == "setup" and saying in GREETING:
        out["pose"] = "start"                      # it isn't about sitting or standing yet, so the coach doesn't either
    out["complete"] = step.complete
    if name == "rest":
        out["next"] = step.upcoming.name
    if name == "idle":
        out["wake"] = C.WAKE_PHRASE if listening else ""
        out["hint"] = under_the_clock(session)
    if name == "results":
        out["rows"] = [[*row, trend] for row, trend in zip(session.rows, session.trends)]
        out["summary"], out["square"] = step.summary, step.square if step.sending else None
    if name == "health":
        told = saying and step.phase in ("answered", "outro")
        out["cards"] = [] if told else CARDS[step.name]
        out["also"] = "" if told else f"Question {step.number + 1} of {len(L.HEALTH)}" if not saying or saying in step.again else saying
    if session.programme is not None:          # only for the prototype's own window: the TV doesn't show it
        plan = session.programme
        out["plan"] = {"session": plan.session, "did": plan.did, "ready": session.can_go_on, "notes": plan.notes()}
    if name == "check":                        # what else is being said, such as "sit down if you can"
        out["also"] = session.check["tip"] or (saying if saying and not saying.endswith("?") else "")
    if name == "help":
        out["help"] = session.help_now
    # Dark while there's something to do, light while there's something to listen to. The change is what says "begin"
    since = step.moving_since() if name == "go" else None
    out["moving"] = since is not None
    if since is not None and step.go_word:
        out["go"] = [step.go_word, round(frame.t - since, 2)]
    return out
