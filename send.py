"""Today's results as a square code on the TV. A phone's camera reads it and opens a new message with the results already
written, and the person picks who to send it to. Renou itself sends nothing, to anyone: the words go from the TV to the
phone as light, and what's in them is only what's on the results screen. It's written as the person would say it,
because they're the one who sends it: first how it went, and then the numbers, for a physiotherapist."""
from datetime import datetime
from urllib.parse import quote

import cv2

import lines as L


def message(summary, rows, today=None, day="", events=()):
    """Short, because every letter makes the code finer and harder to read from a chair."""
    today = today or datetime.now()
    lines = [day, next((L.ME[e] for e in L.EVENTS if e in events), ""), L.as_me(summary["did"])]
    if summary["practise"]:
        lines.append(f"I'm practising: {L.as_me(summary['practise'][0].lower() + summary['practise'][1:])}")
    lines = [line for line in (*lines, f"{summary['when']}." if summary["when"] else "") if line]
    numbers = []
    for label, value, note, discuss in rows:
        if value == "skipped":
            continue
        # Only what the number means nothing without: how long it took, or which way of standing was hard
        extra = " in 30 seconds" if label.startswith("Stand and sit") else f" ({note})" if ": " in note else ""
        value = " ".join(value.split()).replace("L ", "left ").replace(" R ", ", right ")
        numbers.append(f"{label}: {value}{extra}" + " *" * bool(discuss))
    if numbers:
        lines += ["", f"For a physiotherapist, {today.day} {today:%B %Y}:", *numbers]
    if any(row[3] for row in rows):
        lines.append("* worth showing a doctor")
    return "\n".join([*lines, "Measured at home. Not a diagnosis."])


def square(text):
    """The code as rows of "0" and "1", 1 = dark, without the white edge. Opens a message on an iPhone or an Android phone."""
    link = "mailto:?subject=" + quote("My Renou exercises") + "&body=" + quote(text, safe="*(),:;/")
    dark = cv2.QRCodeEncoder.create().encode(link) < 128
    ys, xs = dark.any(axis=1).nonzero()[0], dark.any(axis=0).nonzero()[0]
    return ["".join("1" if v else "0" for v in row) for row in dark[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]]
