"""Saves numbers only, one line per session, and compares with the last one.
A session is saved after every exercise, so stopping halfway loses only the exercise that was going on.
People are compared with their own last session, never with each other."""
import json
import os
import re
from datetime import datetime
from pathlib import Path

FOLDER = Path(__file__).parent / "results"


def _path(participant, folder=None):
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", participant)
    return Path(folder or FOLDER) / f"{safe}.jsonl"


def history(participant, folder=None):
    path = _path(participant, folder)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def save(participant, results, folder=None, session=None):
    """Adds a line, or replaces the one saved earlier in the same session."""
    path = _path(participant, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"participant": participant, "time": datetime.now().isoformat(timespec="seconds"), "results": results}
    lines = [line for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
    if session:
        entry["session"] = session
        lines = [line for line in lines if json.loads(line).get("session") != session]
    part = path.with_suffix(f".{os.getpid()}")
    part.write_text("\n".join([*lines, json.dumps(entry)]) + "\n")
    part.replace(path)                             # all at once, so a crash can't leave half a file


def kind(r):
    """Only like is compared with like: how it was measured, whether the helper gave a hand or they held on to the
    chair, for balance how many stances there were, and for the march how long it was."""
    parts = [r.get("method", "full_body")]         # older files: legs were required
    if r.get("stances", 4) != 4:
        parts.append(f"{r['stances']} stances")
    if "steps" in r and r.get("seconds", 120) != 120:              # older files: always 2 minutes
        parts.append(f"{r['seconds']:g} s")
    if r.get("held"):
        parts.append("holding on")
    if r.get("assisted"):
        parts.append("assisted")
    return ", ".join(parts)


def remember(last, results):
    """Adds results to {exercise: {method: result}}. A count made from trunk sway and one made
    from the knees aren't the same measurement, so each method keeps its own last result."""
    out = {name: dict(methods) for name, methods in last.items()}
    for name, r in results.items():
        if r:
            out.setdefault(name, {})[kind(r)] = r
    return out


def last_results(participant, folder=None):
    """The most recent result of each exercise and method, even if it was skipped last time."""
    latest = {}
    for entry in history(participant, folder):
        latest = remember(latest, entry["results"])
    return latest


HEADLINE = {"chair_stand": "count", "five_stand": "seconds", "tug": "seconds", "balance": "passed",
            "step_test": "steps", "short_march": "steps"}         # the one number worth plotting over time


def past_values(participant, folder=None):
    """{exercise: {method: [headline number, oldest first]}}"""
    out = {}
    for entry in history(participant, folder):
        for name, r in entry["results"].items():
            value = r.get(HEADLINE.get(name)) if r else None
            if value is not None:
                out.setdefault(name, {}).setdefault(kind(r), []).append(value)
    return out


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


def _value(name, r, old):
    """(value, change since last time)"""
    if name == "chair_stand":
        return str(r["count"]), _change(r["count"], old.get("count"), "stands")
    if name == "five_stand" and r["seconds"] is None:
        return f"{r['count']} of 5", ""
    if name in ("five_stand", "tug"):
        if r["seconds"] is None:
            return "not timed", ""
        return f"{r['seconds']:.1f} s", _change(r["seconds"], old.get("seconds"), "s")
    if name == "balance":
        return f"{r['passed']} of {r.get('stances', 4)}", _change(r["passed"], old.get("passed"), "stances")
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
        return f"{r['count']} of {r['goal']}", ""
    if r.get("more_steps") is not None:            # the trend line still shows how the first minute compares
        return str(r["steps"]), f"and {r['more_steps']} in one more minute"
    if name in ("step_test", "short_march"):
        return str(r["steps"]) + " steps" * (name == "short_march"), _change(r["steps"], old.get("steps"), "steps")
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
        out.append((LABELS[name] + " (assisted)" * bool(r.get("assisted")), value, note, r.get("discuss", False)))
    return out
