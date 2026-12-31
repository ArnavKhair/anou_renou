"""Everything on screen. Sized to be read from 4-5 m away: one instruction, one big number."""
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config as C
import lines as L
import pose as P

W, H = 1280, 720
PANEL_H = 172                      # instruction panel along the bottom
COUNTER_W = 306                    # counter column on the left
FULL = (0, 0, W, H)                # x, y, width, height
# During exercises the picture gets its own area, so nothing ever covers the person's feet
FEED = (COUNTER_W, 0, W - COUNTER_W, H - PANEL_H)
# RGB
INK, PAPER, MUTED = (255, 255, 255), (18, 24, 32), (186, 198, 210)
GREEN, AMBER, RED = (92, 214, 150), (255, 194, 77), (255, 92, 92)


@lru_cache(maxsize=32)
def font(size, bold=False):
    for path, index in (("/System/Library/Fonts/HelveticaNeue.ttc", 1 if bold else 0),
                        ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", 0)):
        try:
            return ImageFont.truetype(path, size, index=index)
        except OSError:
            continue
    return ImageFont.load_default(size)


def wrap(draw, text, fnt, width):
    lines = [""]
    for word in text.split():
        trial = f"{lines[-1]} {word}".strip()
        if draw.textlength(trial, font=fnt) <= width or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines


def fit(draw, text, width, height, sizes, bold=True):
    """Largest size at which the text fits the box."""
    for size in sizes:
        fnt = font(size, bold)
        lines = wrap(draw, text, fnt, width)
        if len(lines) * size * 1.2 <= height:
            break
    return fnt, lines, size


# ---- the feed ------------------------------------------------------------
def _placement(aspect, box):
    """Scale and offset that show the whole camera picture, centred in the box."""
    x, y, w, h = box
    scale = min(w / aspect, h)
    return scale, x + (w - scale * aspect) / 2, y + (h - scale) / 2


def to_screen(xy, aspect, box=FULL):
    scale, ox, oy = _placement(aspect, box)
    x = aspect - xy[0] if C.MIRROR else xy[0]
    return int(x * scale + ox), int(xy[1] * scale + oy)


def feed(frame, box=FULL):
    """BGR canvas with the video, skeleton or silhouette inside the box."""
    canvas = np.full((H, W, 3), PAPER[::-1], np.uint8)
    if frame is None:
        return canvas
    scale, ox, oy = _placement(frame.aspect, box)
    w, h = int(scale * frame.aspect), int(scale)
    area = canvas[int(oy):int(oy) + h, int(ox):int(ox) + w]
    area[:] = (46, 37, 28)

    def place(img):
        img = cv2.resize(img, (area.shape[1], area.shape[0]))
        return cv2.flip(img, 1) if C.MIRROR else img

    silhouette = C.FEED_MODE == "silhouette" and frame.mask is not None
    if C.FEED_MODE == "video" and frame.image is not None:
        area[:] = place(frame.image)
    elif silhouette:
        m = np.clip(place(frame.mask.astype(np.float32)), 0, 1)[..., None]
        area[:] = (area * (1 - m) + np.array(GREEN[::-1]) * 0.75 * m).astype(np.uint8)
    if frame.other is not None:
        skeleton(canvas, frame, box, frame.other, MUTED, 3)
    if frame.kp is not None and not silhouette:
        skeleton(canvas, frame, box, frame.kp, GREEN, 5)
    if frame.touch:                    # one has hold of the other
        cv2.circle(canvas, to_screen(frame.touch, frame.aspect, box), 26, AMBER[::-1], 5, cv2.LINE_AA)
    return canvas


def skeleton(canvas, frame, box, kp, colour, wide):
    if frame.image is None or C.FEED_MODE != "video":      # no face to show, so draw a head
        if P.seen(kp, P.NOSE):
            radius = int(0.045 * _placement(frame.aspect, box)[0])
            cv2.circle(canvas, to_screen(kp[P.NOSE], frame.aspect, box), radius, colour[::-1], wide, cv2.LINE_AA)
    for a, b in P.BONES:
        if P.seen(kp, a, b):
            p, q = to_screen(kp[a], frame.aspect, box), to_screen(kp[b], frame.aspect, box)
            cv2.line(canvas, p, q, PAPER[::-1], wide + 4, cv2.LINE_AA)
            cv2.line(canvas, p, q, colour[::-1], wide, cv2.LINE_AA)
    for i in {i for bone in P.BONES for i in bone}:
        if P.seen(kp, i):
            cv2.circle(canvas, to_screen(kp[i], frame.aspect, box), wide + 1, INK[::-1], -1, cv2.LINE_AA)


# ---- screens -------------------------------------------------------------
def _begin(canvas, boxes=()):
    img = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(img, "RGBA")
    for box in boxes:
        draw.rounded_rectangle(box, 18, fill=PAPER + (222,))
    return img, draw


def _end(img):
    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)


def _camera_light(draw, on):
    text = "Camera on" if on else "Camera covered"
    fnt = font(26, True)
    w = draw.textlength(text, font=fnt)
    draw.rounded_rectangle((W - w - 84, 24, W - 24, 72), 24, fill=PAPER + (222,))
    draw.ellipse((W - w - 68, 40, W - w - 52, 56), fill=GREEN if on else MUTED)
    draw.text((W - w - 42, 48), text, font=fnt, fill=INK, anchor="lm")


def message(title, body, camera_on=False, foot=""):
    """Full-screen words, no feed."""
    img, draw = _begin(feed(None))
    fnt, lines, size = fit(draw, title, W - 160, 260, (96, 80, 66))
    y = 170
    for line in lines:
        draw.text((W / 2, y), line, font=fnt, fill=INK, anchor="ma")
        y += size * 1.2
    fnt, lines, size = fit(draw, body, W - 200, 180, (46, 40, 34), bold=False)
    y += 24
    for line in lines:
        draw.text((W / 2, y), line, font=fnt, fill=MUTED, anchor="ma")
        y += size * 1.3
    draw.text((W / 2, H - 48), foot, font=font(26), fill=MUTED, anchor="mm")
    _camera_light(draw, camera_on)
    return _end(img)


def exercise(frame, step):
    hud = step.hud
    canvas = feed(frame, FEED)
    if hud.guide_y is not None:
        _, y = to_screen((0, hud.guide_y), frame.aspect, FEED)
        for x in range(COUNTER_W, W, 44):
            cv2.line(canvas, (x, y), (x + 26, y), AMBER[::-1], 5, cv2.LINE_AA)
    img, draw = _begin(canvas)

    fnt = font(30, True)
    draw.rounded_rectangle((24, 24, 64 + draw.textlength(step.title, font=fnt), 72), 24, fill=PAPER + (222,))
    draw.text((44, 48), step.title, font=fnt, fill=INK, anchor="lm")
    _camera_light(draw, True)

    if hud.legs:
        draw.text((COUNTER_W + 24, 48), "Legs in view: extra detail", font=font(26), fill=GREEN, anchor="lm")
    if hud.big:
        if hud.about:
            draw.text((COUNTER_W / 2, 106), "about", font=font(34), fill=MUTED, anchor="mm")
        size = next(s for s in (220, 180, 140, 110, 80)
                    if draw.textlength(hud.big, font=font(s, True)) <= COUNTER_W - 40 or s == 80)
        draw.text((COUNTER_W / 2, 236), hud.big, font=font(size, True), fill=INK, anchor="mm")
        draw.text((COUNTER_W / 2, 366), hud.unit, font=font(34), fill=MUTED, anchor="mm")

    if hud.progress is not None:
        draw.rectangle((0, H - PANEL_H - 12, W, H - PANEL_H), fill=(70, 80, 92))
        draw.rectangle((0, H - PANEL_H - 12, int(W * min(max(hud.progress, 0), 1)), H - PANEL_H), fill=GREEN)
    room = PANEL_H - 24 - (44 if hud.hint else 0)
    fnt, lines, size = fit(draw, hud.caption, W - 80, room, (54, 46, 40, 34, 30))
    y = H - PANEL_H + 14
    for line in lines:
        draw.text((40, y), line, font=fnt, fill=INK)
        y += size * 1.18
    if hud.hint:
        size = next(s for s in (32, 28, 24) if draw.textlength(hud.hint, font=font(s)) <= W - 80 or s == 24)
        draw.text((40, H - 34), hud.hint, font=font(size), fill=AMBER, anchor="lm")
    return _end(img)


def results(rows):
    img, draw = _begin(feed(None))
    _camera_light(draw, True)
    draw.text((70, 50), "Your results today", font=font(58, True), fill=INK)
    gap = min(112, 490 // max(len(rows), 1))
    y = 150
    for label, value, note, discuss in rows:
        mid = y + gap / 2
        small = next(s for s in (36, 30, 26) if draw.textlength(label, font=font(s)) <= 350 or s == 26)
        draw.text((70, mid), label, font=font(small), fill=MUTED, anchor="lm")
        size = next(s for s in (50, 44, 38, 32) if draw.textlength(value, font=font(s, True)) <= 330 or s == 32)
        draw.text((440, mid), value, font=font(size, True), fill=INK, anchor="lm")
        if note:
            draw.text((800, mid - 17 if discuss else mid), note, font=font(28), fill=MUTED, anchor="lm")
        if discuss:
            draw.text((800, mid + 17 if note else mid), "Worth discussing with your doctor",
                      font=font(27, True), fill=AMBER, anchor="lm")
        y += gap
    if not rows:
        draw.text((70, 190), "No exercises finished this time.", font=font(40), fill=MUTED)
    draw.text((70, H - 48), "These are at-home measurements, not a diagnosis.", font=font(26), fill=MUTED, anchor="lm")
    return _end(img)


def preview(frame, text):
    img, draw = _begin(feed(frame), [(24, H - 80, W - 24, H - 20)])
    draw.text((48, H - 50), text, font=font(28, True), fill=INK, anchor="lm")
    return _end(img)


def draw_session(frame, session):
    """The right screen for wherever the session is."""
    step = session.step
    if session.paused:
        if session.paused == "check":
            return message(L.ALL_RIGHT, "Press the button if you are. Press M if you need help.", camera_on=True)
        if session.paused == "help":
            return message("Help", " ".join(session.help_now), camera_on=True)
        if session.paused == "helper":
            return message("Paused", L.TROUBLE[session.trouble], camera_on=True)
        if session.paused == "covered":
            return message("Paused", "The camera is covered. Uncover it to start this part again.")
        return message("Paused", "Take your time. Press the button to start this part again.",
                       camera_on=not frame.covered)
    if step.name == "idle":
        return message("Hello", session.idle_text, camera_on=not frame.covered, foot=session.idle_foot)
    if step.name in ("where", "uncover", "cover"):
        return message(step.title, step.hud.caption, camera_on=not frame.covered)
    if step.name == "results":
        return results(session.rows)
    return exercise(frame, step)
