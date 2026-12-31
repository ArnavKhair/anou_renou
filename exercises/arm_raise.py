"""Arm raise: how high each arm goes, out to the side and up. Gentle, and done sitting or
standing, so it doubles as a rest between the chair tests. No clinical cut-off."""
import config as C
import lines as L
import pose as P
from .base import Exercise


class ArmRaise(Exercise):
    name, title = "arm_raise", "Arm raise"
    steady_helps = True
    arms_out = True
    intro = {L.HOLDING: L.ARMS_SEATED, L.FREE: L.ARMS}
    not_ready = L.ARMS_READY

    def __init__(self, cal):
        super().__init__(cal)
        if cal.stay_seated:            # nobody asked them to sit down "again"
            self.intro = self.hud.caption = L.ARMS_STAY
        self.peaks = {"left": P.HeldPeak(C.ARM_HOLD_S), "right": P.HeldPeak(C.ARM_HOLD_S)}
        self.hud.unit = "degrees"
        self.up_since = self.down_since = None

    @staticmethod
    def angles(kp):
        return {side: P.arm_angle(kp, side == "left") for side in ("left", "right")}

    def joints(self, kp):
        return all(a is not None for a in self.angles(kp).values())

    def begun(self, frame):
        """Arms already on their way up. The coach has just shown it, so many people go straight in."""
        up = self.facing_me(frame.kp) and all(a is not None and a >= C.ARM_UP for a in self.angles(frame.kp).values())
        self.up_since = (frame.t if self.up_since is None else self.up_since) if up else None
        return up and frame.t - self.up_since >= C.BEGUN_S

    def in_position(self, kp):
        return self.facing_me(kp) and all(a is not None and a < C.ARM_UP for a in self.angles(kp).values())

    def run(self, frame, speaking):
        now = {k: a for k, a in self.angles(frame.kp).items() if a is not None}
        for side, angle in now.items():
            self.peaks[side].update(frame.t, angle)
        best = {side: p.best for side, p in self.peaks.items()}
        most = max((a for a in best.values() if a is not None), default=0.0)
        raised = most >= C.ARM_SOME    # stiff shoulders may stop at 45 degrees, and that's their best, not nothing
        self.hud.caption = L.ARMS_NOW
        self.hud.big = f"{max(now.values()):.0f}°" if now else ""
        self.hud.live = {side: round(a, 1) for side, a in now.items()}
        self.hud.live["best"] = best
        down = raised and len(now) == 2 and max(now.values()) < min(C.ARM_DOWN, 0.7 * most)
        self.down_since = (frame.t if self.down_since is None else self.down_since) if down else None
        lowered = down and (most >= C.ARM_UP or frame.t - self.down_since >= C.ARM_SOME_S)      # not just pausing on the way up
        if lowered or frame.t - self.t0 > C.ARM_MAX_S:
            left, right = (None if a is None or not raised else round(a) for a in (best["left"], best["right"]))
            gap = None if None in (left, right) else abs(left - right)
            self.hud.big = ""
            result = {"left": left, "right": right, "difference": gap}
            if raised:
                self.finish(result, L.ARMS_DONE if most >= C.ARM_UP else L.ARMS_SOME)
            else:
                self.fall_short(result, L.SAW_NONE, L.TRY_AGAIN_ASK, "Try again", L.MOVE_ON)

    def again(self, line=L.ANOTHER_GO):
        super().again(line)
        self.peaks = {side: P.HeldPeak(C.ARM_HOLD_S) for side in self.peaks}
