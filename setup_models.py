"""Downloads the pose models, the voice, the wake word model and the speech model for commands, about 440 MB in all.
Then it records Renou's lines, so run it again after changing lines.py. Needs internet the first time only.
After this, everything runs offline."""
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import config as C

POSE_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/{0}/float16/latest/{0}.task"
VOICE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/{}"

COMMAND_URL = "https://alphacephei.com/vosk/models/{}.zip"


def fetch(path, what, size, url):
    target = Path(__file__).parent / path
    if target.exists():
        print(f"{what} already here: {target.name}")
        return
    print(f"Downloading {what.lower()} (about {size} MB)...")
    target.parent.mkdir(exist_ok=True)
    part = target.with_suffix(".part")
    urllib.request.urlretrieve(url, part)
    part.rename(target)            # so a broken download never looks finished


def main():
    for path, size in ((C.POSE_MODEL_BEST, 30), (C.POSE_MODEL, 9)):
        fetch(path, "Pose model", size, POSE_URL.format(Path(path).stem))
    for path, size in zip(C.VOICE_MODEL, (326, 28)):
        fetch(path, "Voice", size, VOICE_URL.format(Path(path).name))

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

    from voice import prepare
    prepare()
    print("Done.")


if __name__ == "__main__":
    main()
