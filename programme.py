"""Where someone is in their weeks with Renou: which session they're on, and how much of each exercise.

What's measured (stands in 30 seconds, balance, a turn, a minute's march) stays the same, so that it can be compared.
What's practised (`GOALS` in config.py) goes up a little at a time: one exercise per session, after it went well twice
running. It comes down again at once if it was too much.

A new session never begins by itself. In the prototype someone clicks "Start next session"; until then, however often the app is
opened, it's the same session, and doing it again replaces how it went. It's kept in `results/<participant>.plan.json`."""
import json
import os

import config as C
import lines as L
import results as R

KEPT = ("session", "did", "levels", "good", "done", "shaky", "stop", "changes", "health", "frame")


def key(name, held):
    """With a hand on the chair and without are two different things to be good at."""
    return name + ":held" * bool(held)


class Programme:
    def __init__(self, participant=None, folder=None):
        """Without a participant nothing is saved: for the simulation."""
        self.session = 1
        self.did = False               # something was done in this session, so the next one can begin
        self.levels = {}               # {key: how many steps up from the start}
        self.good = {}                 # {key: how many times running it went well at this level}
        self.done = {}                 # {key: "good", "same" or "hard"}, this session
        self.shaky = self.stop = False             # unsteady; or something a doctor should hear about first
        self.changes = {}              # {key: [last time, now]}, what's different in this session
        self.health = ""               # from setting up: "ok", "ask" (a doctor, first) or "told" (they have). "" = not asked
        self.frame = False             # they walk with a frame or a stick
        self.path = R.path(participant, folder).with_suffix(".plan.json") if participant else None
        self.entries = R.history(participant, folder) if participant else []
        if self.path and self.path.exists():
            kept = json.loads(self.path.read_text())
            for name in KEPT:
                setattr(self, name, kept.get(name, getattr(self, name)))

    def save(self):
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        part = self.path.with_suffix(f".{os.getpid()}")
        part.write_text(json.dumps({name: getattr(self, name) for name in KEPT}, indent=1) + "\n")
        part.replace(self.path)

    # ---- what came before this session
    @property
    def before(self):
        return [e for e in self.entries if e.get("number", 0) < self.session]

    def last(self):
        return R.last_of(self.before)

    def past(self):
        return R.past_of(self.before)

    # ---- how it went
    def note(self, go, results, events=(), avoid=(), hold=False, practice=True):
        """After every exercise. `go` is one time through; a second go at the same session has another."""
        self.entries = [e for e in self.entries if e.get("session") != go]
        self.entries.append({"session": go, "number": self.session, "results": results, "events": list(events)})
        self.did = self.did or any(results.values())
        self.stop = self.stop or any(e in L.SERIOUS for e in events)
        if practice:
            self.shaky = R.unsteady(results, events)
            for name, steps in C.GOALS.items():
                r = results.get(name)
                if r:
                    k = key(name, r.get("held"))
                    goal = steps[min(self.levels.get(k, 0), len(steps) - 1)]
                    full = not r.get("unfinished") and r.get("goal", goal) == goal
                    self.done[k] = "hard" if r.get("unfinished") or name in avoid else "good" if full and not r.get("cues") and not r.get("assisted") else "same"
                elif name in avoid:
                    self.done[key(name, hold and name in C.HOLDABLE)] = "hard"
        self.save()

    # ---- on to the next
    def next(self, away=False):
        """Only when someone asks for it. False if there's nothing to go on from yet."""
        if not self.did:
            return False
        self.changes = {}
        for k, how in self.done.items():
            self.good[k] = self.good.get(k, 0) + 1 if how == "good" else 0
        hard = [k for k, how in self.done.items() if how == "hard"]
        if self.stop or away:          # after a bad day, or weeks without: everything a step easier
            hard, self.good = list(self.levels), {}
        for k in hard:
            self._move(k, -1)
        if not hard and not self.shaky and not self.stop and not away:
            order = list(C.GOALS)
            ready = [k for k in self.done if self.good.get(k, 0) >= C.UP_AFTER and self.levels.get(k, 0) + 1 < len(C.GOALS[k.split(":")[0]])]
            if ready:                  # the one that has gone up least
                self._move(min(ready, key=lambda k: (self.levels.get(k, 0), order.index(k.split(":")[0]))), 1)
        self.session += 1
        self.did = self.shaky = self.stop = False
        self.done = {}
        self.save()
        return True

    def _move(self, k, by):
        steps, was = C.GOALS[k.split(":")[0]], self.levels.get(k, 0)
        now = min(max(was + by, 0), len(steps) - 1)
        self.good[k] = 0
        if now != was:
            self.levels[k] = now
            self.changes[k] = [steps[was], steps[now]]

    def notes(self):
        """What's different this time, for whoever runs the prototype."""
        if self.session == 1:
            return ["The starting numbers."]
        unit = lambda k: " seconds" if k.startswith("short_march") else ""
        out = [f"{R.LABELS[k.split(':')[0]]}{' with the chair' * k.endswith(':held')}: {now}{unit(k)}, {'up' if now > was else 'down'} from {was}."
               for k, (was, now) in self.changes.items()]
        return out or ["The same amount as last time."]
