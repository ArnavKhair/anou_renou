"""Saves numbers only, one line per session, and compares with the last one.
A session is saved after every exercise, so stopping halfway loses only the exercise that was going on.
People are compared with their own last session, never with each other."""
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

import config as C
import lines as L

FOLDER = Path(__file__).parent / "results"


def path(participant, folder=None):
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", participant)
    return Path(folder or FOLDER) / f"{safe}.jsonl"


def history(participant, folder=None):
    file = path(participant, folder)
    if not file.exists():
        return []
    return [json.loads(line) for line in file.read_text().splitlines() if line.strip()]


def save(participant, results, folder=None, session=None, events=(), about="", number=None):
    """Adds a line, or replaces the one saved earlier in the same go. `number`: which session it was, see programme.py."""
    file = path(participant, folder)
    file.parent.mkdir(parents=True, exist_ok=True)
    entry = {"participant": participant, "time": datetime.now().isoformat(timespec="seconds"), "results": results}
    entry.update({k: v for k, v in (("events", list(events)), ("about", about), ("number", number)) if v})
    lines = [line for line in file.read_text().splitlines() if line.strip()] if file.exists() else []
    if session:
        entry["session"] = session
        lines = [line for line in lines if json.loads(line).get("session") != session]
    part = file.with_suffix(f".{os.getpid()}")
    part.write_text("\n".join([*lines, json.dumps(entry)]) + "\n")
    part.replace(file)                             # all at once, so a crash can't leave half a file


def kind(r):
    """Only like is compared with like: how it was measured, whether the helper gave a hand or they held on to the
    chair, for balance how many stances there were, and for the march how long it was."""
    parts = [r.get("method", "full_body")]         # older files: legs were required
    if r.get("stances", 4) != 4:
        parts.append(f"{r['stances']} stances")
    if "steps" in r and r.get("seconds", 120) != 120:              # older files: always 2 minutes, and an easy march of 45 seconds doesn't say
        parts.append(f"{r['seconds']:g} s")
    if r.get("held"):
        parts.append("holding on")
    if r.get("chair_used"):
        parts.append("the chair on a second go")
    if r.get("assisted"):
        parts.append("assisted")
    if r.get("partial"):               # stopped before the end, so there's no telling how it would have gone
        parts.append("partial")
    return ", ".join(parts)


def remember(last, results):
    """Adds results to {exercise: {method: result}}. A count made from trunk sway and one made
    from the knees aren't the same measurement, so each method keeps its own last result."""
    out = {name: dict(methods) for name, methods in last.items()}
    for name, r in results.items():
        if r:
            out.setdefault(name, {})[kind(r)] = r
    return out


def wobbly(results):
    """Feet together, or half a step, not held for the full time without a chair. Then standing free isn't for today."""
    r = results.get("balance")
    if not r or r.get("held"):
        return False
    # By the first go: they may have held on for the second
    return r["passed"] < 2 and not r.get("partial") or any(n > 1 for n in r.get("tries", [])[:2])


def unsteady(results, events):
    return wobbly(results) or "stumble" in events


def wobbly_last_time(participant, folder=None):
    past = history(participant, folder)
    return bool(past) and unsteady(past[-1]["results"], past[-1].get("events", []))


def last_of(entries):
    """The most recent result of each exercise and method, even if it was skipped last time."""
    latest = {}
    for entry in entries:
        latest = remember(latest, entry["results"])
    return latest


def last_results(participant, folder=None):
    return last_of(history(participant, folder))


HEADLINE = {"chair_stand": "count", "five_stand": "seconds", "tug": "seconds", "balance": "passed",
            "step_test": "steps", "short_march": "steps"}         # the one number worth plotting over time


def past_of(entries):
    """{exercise: {method: [headline number, oldest first]}}. Of several goes at the same session, only the last."""
    found = {}
    for i, entry in enumerate(entries):
        for name, r in entry["results"].items():
            value = r.get(HEADLINE.get(name)) if r else None
            if value is not None:
                found.setdefault(name, {}).setdefault(kind(r), {})[entry.get("number") or -1 - i] = value
    return {name: {how: list(values.values()) for how, values in kinds.items()} for name, kinds in found.items()}


def past_values(participant, folder=None):
    return past_of(history(participant, folder))


def trend(name, r, past):
    """Earlier numbers measured the same way, then today's. Empty if there's nothing to compare."""
    today = r.get(HEADLINE.get(name)) if r else None
    before = past.get(name, {}).get(kind(r), []) if r else []
    return [*before[-7:], today] if today is not None and before else []


def _change(now, before, unit):
    if now is None or before is None:
        return ""
    diff = round(now - before, 1)
    if diff == 0:
        return "same as last time"
    if abs(diff) == 1 and len(unit) > 2:
        unit = unit.removesuffix("s")          # 1 stand, 1 step
    fewer = "fewer" if unit in ("stand", "stands", "step", "steps") else "less"
    return f"{abs(diff):g} {unit} {'more' if diff > 0 else fewer} than last time"


def _pair(r, show):
    """Left and right values side by side."""
    return "   ".join(f"{side[0].upper()} {show(r[side])}" for side in ("left", "right") if r[side] is not None)


LABELS = {"chair_stand": "Stand and sit", "five_stand": "Five quick stands", "tug": "Short walk",
          "arm_raise": "Arm raise", "balance": "Balance", "turn": "Turn on the spot", "reach": "Reach forward",
          "step_test": "Steps in 1 minute", "dual_task": "March and count",
          "easy_stand": "Easy stands", "heel_raise": "Heel raises", "side_step": "Side steps",
          "back_step": "Steps back", "short_march": "Easy march"}


STANCES = ["Feet together", "Half step", "Heel to toe", "One leg"]


def _value(name, r, old):
    """(value, what it means or how it compares with last time)"""
    if name == "chair_stand":
        return str(r["count"]), _change(r["count"], old.get("count"), "stands") or "in 30 seconds"
    if name == "five_stand" and r["seconds"] is None:
        return f"{r['count']} of 5", ""
    if name in ("five_stand", "tug"):
        if r["seconds"] is None:
            return "not timed", ""
        return f"{r['seconds']:.1f} s", _change(r["seconds"], old.get("seconds"), "s")
    if name == "balance":
        value, holds = f"{r['passed']} of {r.get('stances', 4)}", r.get("holds")
        if holds and holds[-1] < C.HOLD_S and not r.get("partial"):       # say which one, and how far they got
            again = ", second try" if r.get("tries", [1])[-1] > 1 else ""
            return value, f"{STANCES[len(holds) - 1]}: {holds[-1]:g} of {C.HOLD_S:g} seconds{again}"
        if r.get("chair_used"):
            return value, f"{STANCES[r['tries'].index(2)]}: second try, with the chair"
        return value, _change(r["passed"], old.get("passed"), "stances") or "ways of standing, 10 seconds each"
    if name == "arm_raise":
        return _pair(r, lambda a: f"{a}°") or "not measured", ""
    if name == "turn":
        return _pair(r, lambda s: f"{s:.1f} s") or "not timed", ""
    if name == "reach":
        if r["cm"] is not None:
            return f"about {r['cm']:.0f} cm", _change(r["cm"], old.get("cm"), "cm")
        if r["torsos"] is None:
            return "not measured", ""
        return f"{r['torsos']:.2f} torsos", _change(r["torsos"], old.get("torsos"), "torsos")
    if "goal" in r:                                # a set number, so there's nothing to beat
        more = r["count"] - old.get("count", r["count"])           # only the good news: a set number is nothing to fall short of
        return f"{r['count']} of {r['goal']}", f"{more} more than last time" if more > 0 else ""
    if r.get("more_steps") is not None:            # the trend line still shows how the first minute compares
        return str(r["steps"]), f"and {r['more_steps']} in one more minute"
    if name in ("step_test", "short_march"):
        return str(r["steps"]) + " steps" * (name == "short_march"), _change(r["steps"], old.get("steps"), "steps") or "with each leg"
    change = r["change_percent"]
    return ("not measured" if change is None else f"{change:+d}% pace"), ""


def rows(results, last=None):
    """[(label, value, note, worth_discussing)] for the results screen."""
    out = []
    for name, r in results.items():
        if not r:
            out.append((LABELS[name], "skipped", "", False))
            continue
        old = (last or {}).get(name, {}).get(kind(r), {})
        value, note = _value(name, r, old)
        if r["confidence"] == "low" and "goal" not in r and value[0] in "+-0123456789":
            value = f"about {value}"
        elif name == "back_step":      # seen from the front, a step back is only someone getting a little smaller
            value = f"about {value}"
        out.append((LABELS[name] + " (with a hand)" * bool(r.get("assisted")), value, note, r.get("discuss", False)))
    return out


def practise(results, avoid=()):
    """The one thing worth working on: a balance stance first, then something Renou had to say, then whatever was cut short."""
    results = {name: r for name, r in results.items() if name not in avoid}        # never what hurt, or made them stumble
    balance = results.get("balance")
    if balance and balance["passed"] < balance.get("stances", 4) and not balance.get("partial"):
        return L.PRACTISE["balance"][len(balance["holds"]) - 1]          # the last one they could do, not the one they couldn't
    cues = {cue: n for r in results.values() if r for cue, n in r.get("cues", {}).items()}
    if cues:
        return L.PRACTISE[max(cues, key=cues.get)]
    for name, r in results.items():
        if r and "goal" in r and r["count"] < r["goal"]:
            return L.PRACTISE[name]
    return ""


def summary(results, last=None, total=None, checkup=False, today=None, events=(), avoid=(), away=False, count=0):
    """What someone wants to know when they've finished: how it went, one thing to practise, and when to do it again."""
    event = next((L.EVENTS[e] for e in L.EVENTS if e in events), "")
    stop = any(e in L.SERIOUS for e in events)     # nothing to work on and no date: a doctor comes first
    if not any(results.values()):
        return {"did": "" if event else L.RESULTS_NONE, "event": event, "better": "", "practise": "", "next": "", "when": ""}
    done, tried = sum(bool(r) and not r.get("unfinished") for r in results.values()), sum(map(bool, results.values()))
    better = fewer = ""
    for name, r in results.items() if not away else ():            # after weeks away there's nothing fair to compare with
        old = (last or {}).get(name, {}).get(kind(r), {}) if r else {}
        more, quicker = r and r.get(HEADLINE.get(name)), name in ("five_stand", "tug")
        before = old.get(HEADLINE.get(name))
        if more is not None and before is not None and (more < before if quicker else more > before):
            better = L.better(LABELS[name], _change(more, before, {"count": "stands", "seconds": "s", "passed": "stances"}.get(HEADLINE[name], "steps")))
            break
        if name in L.FEWER and more is not None and before and more <= before * (1 - C.FEWER_SHARE):
            fewer = fewer or L.FEWER[name]
    better = better if not fewer else fewer        # not only the good news
    if not better:
        better = L.AFTER_A_BREAK if away else L.nth(count) if count and count % C.NTH == 0 else ""
    day = ((today or datetime.now()) + timedelta(days=C.NEXT_DAYS)).weekday()
    doctor = any(r and r.get("discuss") for r in results.values())
    return {"did": L.DID_SEATED if "seated" in events else L.did(done, total or len(results), tried), "event": event,
            "better": "" if stop else better, "practise": "" if stop or {"seated", "pain"} & set(events) else practise(results, avoid),
            "next": "" if stop else L.NEXT_CHECKUP if checkup else L.next_time(day),
            "when": "" if stop else "Next check-up: in a few weeks" if checkup else f"Next time: {L.DAYS[day]}",
            "doctor": doctor}


def spoken(s):
    """The summary, out loud."""
    todo = f"{L.PRACTISE_LEAD} {s['practise']}" if s["practise"] else ""
    return " ".join(filter(None, [s["event"], s["did"], s["better"], L.SHOW_DOCTOR if s.get("doctor") else "", todo, s["next"]]))


def lower_twice(name, r, past):
    """Less than last time, and last time was less than the time before: worth showing a doctor."""
    before = past.get(name, {}).get(kind(r), []) if r and name in L.FEWER else []
    return len(before) > 1 and r[HEADLINE[name]] < before[-1] < before[-2] and r[HEADLINE[name]] <= before[-2] * (1 - C.FEWER_SHARE)


def unwell_last_time(participant, folder=None):
    past = history(participant, folder)
    return next((e for e in L.SERIOUS if past and e in past[-1].get("events", [])), None)


def last_day(participant, folder=None):
    past = history(participant, folder)
    return datetime.fromisoformat(past[-1]["time"]).date() if past else None


def next_day(participant, folder=None):
    """The date Renou said they'd do this again, or None if they never have."""
    past = history(participant, folder)
    if past and any(e in L.SERIOUS for e in past[-1].get("events", [])):
        return None                    # they were told to see a doctor first
    return datetime.fromisoformat(past[-1]["time"]).date() + timedelta(days=C.NEXT_DAYS) if past else None
