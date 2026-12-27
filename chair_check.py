"""Optional: is there a chair in view? Only runs if `pip install ultralytics` was done.
It gives a hint on screen and never blocks the session."""
from pathlib import Path

CHAIR = 56                         # "chair" in the COCO classes
_model = None


def chair_in_view(image):
    """True / False, or None when the check isn't available."""
    global _model
    if image is None:
        return None
    try:
        from ultralytics import YOLO
    except ImportError:
        return None
    try:
        if _model is None:
            folder = Path(__file__).parent / "models"
            folder.mkdir(exist_ok=True)
            _model = YOLO(str(folder / "yolo11n.pt"))        # downloads itself the first time
        return len(_model.predict(image, classes=[CHAIR], conf=0.35, verbose=False)[0].boxes) > 0
    except Exception as e:
        print(f"Chair check skipped: {e}")
        return None
