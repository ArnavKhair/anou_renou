"""Downloads the pose model, the wake word model and the speech model for commands. Run once; needs internet.
After this, everything runs offline."""
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import config as C

POSE_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_full/float16/latest/pose_landmarker_full.task")

COMMAND_URL = "https://alphacephei.com/vosk/models/{}.zip"


def main():
    target = Path(__file__).parent / C.POSE_MODEL
    if target.exists():
        print(f"Pose model already here: {target.name}")
    else:
        print("Downloading the pose model (about 9 MB)...")
        target.parent.mkdir(exist_ok=True)
        part = target.with_suffix(".part")
        urllib.request.urlretrieve(POSE_URL, part)
        part.rename(target)        # so a broken download never looks finished

    target = Path(__file__).parent / C.COMMAND_MODEL
    if target.exists():
        print(f"Speech model already here: {target.name}")
    else:
        print("Downloading the speech model for commands (about 40 MB)...")
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            part = Path(folder) / "model.zip"
            urllib.request.urlretrieve(COMMAND_URL.format(target.name), part)
            with zipfile.ZipFile(part) as z:
                z.extractall(folder)
            (Path(folder) / target.name).rename(target)

    print(f'Downloading the "{C.WAKE_PHRASE}" wake word...')
    from openwakeword.utils import download_models
    download_models([C.WAKE_WORD])
    print("Done.")


if __name__ == "__main__":
    main()
