"""Finds the helper by looking a second time, with the first person painted out.

Asked for two people at once, the pose model nearly always settles for one when they stand side by side: it's made to
find a single person. So there are two trackers, each following one body. The second only gets a painted-over picture
until it has found someone; after that it keeps to them by itself, and a hand on the first person's arm isn't painted over."""
import numpy as np

import config as C
import pose as P
from follow import middle, size

SCALE = 60                         # the painting is worked out in a picture this many pixels high
LIMBS = [(P.L_SHOULDER, P.L_ELBOW), (P.L_ELBOW, P.L_WRIST), (P.R_SHOULDER, P.R_ELBOW), (P.R_ELBOW, P.R_WRIST)]
TRUNK = [P.L_SHOULDER, P.R_SHOULDER, P.R_HIP, P.L_HIP]
LEGS = [P.L_HIP, P.R_HIP, P.R_KNEE, P.L_KNEE, P.R_ANKLE, P.L_ANKLE]


def outline(kp, aspect):
    """Where someone is, roughly and generously, loose clothes included. 255 inside, in a small picture."""
    import cv2
    mask = np.zeros((SCALE, round(SCALE * aspect)), np.uint8)
    at = np.clip(kp[:, :2] * SCALE, -500, 500).round().astype(int)
    thick = max(int(0.3 * size(kp) * SCALE), 1)
    for part in (TRUNK, LEGS):
        hull = cv2.convexHull(at[part])
        cv2.fillConvexPoly(mask, hull, 255)
        cv2.polylines(mask, [hull], True, 255, thick)
    for a, b in LIMBS:
        cv2.line(mask, at[a].tolist(), at[b].tolist(), 255, max(int(0.7 * thick), 1))
    cv2.circle(mask, at[P.NOSE].tolist(), max(int(0.38 * size(kp) * SCALE), 1), 255, -1)
    return mask


def paint_out(image, mask):
    """The picture with that part filled in from what's around it."""
    import cv2
    h, w = image.shape[:2]
    small = cv2.resize(image, mask.shape[::-1], interpolation=cv2.INTER_AREA)
    fill = cv2.resize(cv2.inpaint(small, mask, 2, cv2.INPAINT_TELEA), (w, h))
    return np.where(cv2.resize(mask, (w, h))[..., None] > 127, fill, image)


def someone_else(kp, first, mask):
    """False if the second look only found the first person again, or saw a ghost in the painting: a real head is
    never where the first person is."""
    if P.dist(middle(kp), middle(first)) < C.SAME_BODY * size(first) and abs(np.log(size(kp) / size(first))) < 0.4:
        return False
    x, y = (kp[:11, :2].mean(axis=0) * SCALE).astype(int)
    inside = 0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and mask[y, x] > 0
    return not inside
