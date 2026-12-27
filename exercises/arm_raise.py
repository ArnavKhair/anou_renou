"""Arm raise: how high each arm goes, out to the side and up. Gentle, and done sitting or
standing, so it doubles as a rest between the chair tests. No clinical cut-off."""
import config as C
import pose as P
from .base import Exercise


class ArmRaise(Exercise):
    name, title = "arm_raise", "Arm raise"
    steady_helps = True
    intro = ("Arm raise. Stay where you are, facing me. When I say go, lift both arms out to the sides and up, "
             "as high as is comfortable. Hold for a moment, then lower them.")
    not_ready = "Please face me, with your arms by your sides"

    def __init__(self, cal):
        super().__init__(cal)
        self.peaks = {"left": P.HeldPeak(C.ARM_HOLD_S), "right": P.HeldPeak(C.ARM_HOLD_S)}
        self.hud.unit = "degrees"

    @staticmethod
    def angles(kp):
        return {side: P.arm_angle(kp, side == "left") for side in ("left", "right")}

    def joints(self, kp):
        return all(a is not None for a in self.angles(kp).values())

    def in_position(self, kp):
        return self.facing_me(kp) and all(a is not None and a < C.ARM_UP for a in self.angles(kp).values())

    def run(self, frame, speaking):
        now = {k: a for k, a in self.angles(frame.kp).items() if a is not None}
        for side, angle in now.items():
            self.peaks[side].update(frame.t, angle)
        best = {side: p.best for side, p in self.peaks.items()}
        raised = [a for a in best.values() if a is not None and a >= C.ARM_UP]
        self.hud.caption = "Arms out to the sides and up, then lower them"
        self.hud.big = f"{max(now.values()):.0f}°" if now else ""
        self.hud.live = {side: round(a, 1) for side, a in now.items()}
        self.hud.live["best"] = best
        lowered = len(now) == 2 and max(now.values()) < C.ARM_DOWN
        if (raised and lowered) or frame.t - self.t0 > C.ARM_MAX_S:
            left, right = (None if a is None or not raised else round(a) for a in (best["left"], best["right"]))
            gap = None if None in (left, right) else abs(left - right)
            self.hud.big = ""
            self.finish({"left": left, "right": right, "difference": gap},
                        "Lovely. Arms down and relax." if raised else "That's all right. Let's move on.")
