"""Level 1 pose source: a webcam plus MediaPipe Pose Landmarker.

Anything with read() -> Frame and close() can take its place (Record3D in Level 2,
DepthAI in Level 3) without touching the exercises.

    python pose_source.py --list         # which cameras are there?
    python pose_source.py --preview      # built-in camera: skeleton + FPS
    python pose_source.py --preview 1    # a particular camera
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

import config as C
from pose import Frame
from steady import Steady

HERE = Path(__file__).parent


def list_cameras():
    """[(index, name)] on macOS. OpenCV numbers Mac cameras by sorting their unique IDs,
    so do the same here. This doesn't switch any camera on."""
    if sys.platform != "darwin":
        return []
    try:
        out = subprocess.run(["system_profiler", "SPCameraDataType", "-json"],
                             capture_output=True, text=True, timeout=15).stdout
        cams = json.loads(out).get("SPCameraDataType", [])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    cams.sort(key=lambda c: c.get("spcamera_unique-id", ""))
    return [(i, c.get("_name", "unknown")) for i, c in enumerate(cams)]


def find_builtin():
    """Index of the Mac's own camera. With an iPhone nearby it isn't always 0."""
    for i, name in list_cameras():
        if any(word in name.lower() for word in ("facetime", "built-in", "macbook")):
            return i
    return 0


class CameraSource:
    def __init__(self, camera=None):
        import cv2
        import mediapipe as mp
        from mediapipe.tasks import python as tasks
        from mediapipe.tasks.python import vision

        self.cv2, self.mp = cv2, mp
        model = HERE / C.POSE_MODEL
        if not model.exists():
            raise SystemExit(f"Pose model not found at {model}\nRun:  python setup_models.py")

        if camera is None:
            camera = C.CAMERA if C.CAMERA is not None else find_builtin()
        self.cap = self._open(camera)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAMERA_SIZE[0])
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAMERA_SIZE[1])
        if not self.cap.isOpened():
            raise SystemExit(
                f"Couldn't open camera {camera}. macOS gives camera access to the app that starts Renou, and some apps "
                "can't ask for it. Start it by double-clicking `Start Renou.command`, which uses Terminal.\n"
                "If that fails too, turn on Terminal in System Settings > Privacy & Security > Camera, then quit and "
                "reopen Terminal. `python pose_source.py --list` shows the cameras.")

        self.want_mask = C.FEED_MODE == "silhouette"
        self.landmarker = self._landmarker(vision, tasks.BaseOptions, model)
        self.steady = Steady()
        self.start = time.monotonic()
        self.last_ms = -1
        self.pose_on = True        # the app turns this off outside sessions
        self.misses = 0

    def _landmarker(self, vision, base, model):
        """The most accurate model on the graphics chip if it will run there, or else the smaller one."""
        best = HERE / C.POSE_MODEL_BEST
        gpu = base.Delegate.GPU
        for path, delegate in [(best, gpu), (model, gpu), (model, base.Delegate.CPU)]:
            try:
                landmarker = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                    base_options=base(model_asset_path=str(path), delegate=delegate),
                    running_mode=vision.RunningMode.VIDEO,
                    num_poses=1,
                    output_segmentation_masks=self.want_mask,
                ))
                if path != best:
                    print("Using the smaller pose model, so the skeleton may be less exact. "
                          "`python setup_models.py` downloads the better one.")
                self.on_gpu = delegate == gpu
                return landmarker
            except Exception as e:
                problem = e
        raise SystemExit(f"The pose model wouldn't start: {problem}")

    def _open(self, camera, wait_s=30):
        """Opens the camera. The first time, macOS asks for permission and OpenCV fails straight
        away, so keep trying for a while: quitting would take the question off the screen."""
        cap = self.cv2.VideoCapture(camera)
        if cap.isOpened() or sys.platform != "darwin":
            return cap
        print(f"Waiting up to {wait_s} seconds for the camera. If macOS asks for access, click Allow.", flush=True)
        give_up = time.monotonic() + wait_s
        while not cap.isOpened() and time.monotonic() < give_up:
            time.sleep(1)
            cap = self.cv2.VideoCapture(camera)
        return cap

    def read(self):
        """Next Frame, or None once the camera has stopped."""
        ok, image = self.cap.read()
        while not ok:
            self.misses += 1
            if self.misses > 50:
                return None
            time.sleep(0.02)
            ok, image = self.cap.read()
        self.misses = 0
        t = time.monotonic() - self.start
        h, w = image.shape[:2]
        grey = self.cv2.cvtColor(self.cv2.resize(image, (160, 90)), self.cv2.COLOR_BGR2GRAY)
        frame = Frame(t=round(t, 4), image=image, aspect=w / h,
                      brightness=round(float(grey.mean()), 1), contrast=round(float(grey.std()), 1))
        if self.pose_on and not frame.covered:
            self._pose(frame, w / h)
        return frame

    def _pose(self, frame, aspect):
        # The graphics chip needs the fourth channel
        rgb = self.cv2.cvtColor(frame.image, self.cv2.COLOR_BGR2RGBA if self.on_gpu else self.cv2.COLOR_BGR2RGB)
        kind = self.mp.ImageFormat.SRGBA if self.on_gpu else self.mp.ImageFormat.SRGB
        ms = max(int(frame.t * 1000), self.last_ms + 1)      # must always increase
        self.last_ms = ms
        out = self.landmarker.detect_for_video(
            self.mp.Image(image_format=kind, data=rgb), ms)
        if not out.pose_landmarks:
            return
        raw = np.array([[p.x * aspect, p.y, p.visibility] for p in out.pose_landmarks[0]])
        # A joint guessed outside the picture isn't a measurement
        outside = (raw[:, 0] < 0) | (raw[:, 0] > aspect) | (raw[:, 1] < 0) | (raw[:, 1] > 1)
        raw[outside, 2] = 0.0
        frame.kp = self.steady(frame.t, raw).round(5)
        if self.want_mask and out.segmentation_masks:
            frame.mask = np.squeeze(out.segmentation_masks[0].numpy_view()).copy()

    def close(self):
        self.cap.release()
        self.landmarker.close()


def preview(camera):
    import cv2
    import overlay
    import pose as P
    from calibrate import framing_problem

    src = CameraSource(camera)
    times = []
    print("Press q in the window to quit.")
    while True:
        frame = src.read()
        if frame is None:
            break
        times = (times + [frame.t])[-30:]
        fps = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 else 0
        state = "COVERED" if frame.covered else (framing_problem(frame.kp) or "Framing is good")
        if P.feet_seen(frame.kp):
            state += " (legs too)"
        screen = overlay.preview(frame, f"{state}   |   {fps:.0f} fps, "
                                        f"brightness {frame.brightness:.0f}, contrast {frame.contrast:.0f}")
        cv2.imshow("Renou camera check", screen)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            break
    src.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Camera check")
    ap.add_argument("--list", action="store_true", help="list the cameras")
    ap.add_argument("--preview", nargs="?", const=-1, type=int, metavar="N",
                    help="show the skeleton; N picks a camera, leave it out for the built-in one")
    args = ap.parse_args()
    if args.preview is not None:
        preview(None if args.preview < 0 else args.preview)
    else:
        builtin = find_builtin()
        for i, name in list_cameras():
            print(f"{i}: {name}{'   <- used by default' if i == builtin else ''}")
