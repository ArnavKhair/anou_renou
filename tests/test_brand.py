"""The look stays what it's meant to be: the team's colours only, flat, and readable (WCAG AA) in every scene."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
FILES = [f for f in WEB.iterdir() if f.suffix in (".css", ".js", ".html", ".svg")]
GRAYS = "3f3734 564c47 6c625b 837871 998e87 b0a59e c7bdb6 ddd5cf f4ede8 f6f5f5 ffffff".split()
ORANGE_70, ITS_EDGE, TEALS = "b05215", "6c2b00", ["2d727e", "70d3e4"]


def contrast(a, b):
    def light(c):
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    hi, lo = sorted((light(a), light(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def over(glass, behind):
    """What a see-through window looks like with the camera's picture behind it."""
    a = int(glass[7:9], 16) / 255
    return [a * c + (1 - a) * behind for c in rgb(glass)]


def test_every_scene_is_readable():
    css = (WEB / "brand.css").read_text()
    themes = [dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6,8})", rule)) for rule in re.findall(r"^\S.*\{ (--bg:.*)\}$", css, re.M)]
    assert len(themes) == 4
    for c in themes:
        assert contrast(rgb(c["ink"]), rgb(c["bg"])) >= 7 and contrast(rgb(c["sign"]), rgb(c["bg"])) >= 3, c["bg"]
        for behind in (0, 1):                      # the worst the camera can put there: all black, all white
            for words in ("ink", "soft"):
                assert contrast(rgb(c[words]), over(c["glass"], behind)) >= 4.5, (words, c["glass"], behind)
    assert contrast(rgb("#" + ORANGE_70), rgb("#ffffff")) >= 4.5


def test_only_the_teams_colours_and_no_gradients():
    for f in FILES:
        text = f.read_text()
        assert not re.search(r"gradient\(|createLinearGradient|createRadialGradient|rgba?\(|hsla?\(|<\w+Gradient", text), f.name
        for h in re.findall(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", text):
            assert h[:6].lower() in [*GRAYS, ORANGE_70, ITS_EDGE, *TEALS], f"{f.name}: #{h} isn't one of the team's"
