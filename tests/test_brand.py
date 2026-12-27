"""The brand colours stay readable: WCAG AA for every pairing the screens use."""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "web" / "brand.css"
# (text or graphic, what it's on, contrast needed)
PAIRS = [("ink", "bg", 4.5), ("soft", "bg", 4.5), ("ink", "panel", 4.5), ("button-ink", "button", 4.5),
         ("hot", "bg", 3), ("good", "bg", 3), ("button", "bg", 3)]


def contrast(a, b):
    def light(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((light(a), light(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_every_scene_meets_wcag_aa():
    rules = re.findall(r"^\S.*\{ (--bg:.*)\}$", CSS.read_text(), re.M)
    themes = [dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6})", rule)) for rule in rules]
    assert len(themes) == 4
    for c in themes:
        for a, b, need in PAIRS:
            assert contrast(c[a], c[b]) >= need, (a, b, c["bg"], round(contrast(c[a], c[b]), 2))
