"""Small drawing kit: tokens, embedded fonts, measured text. One look for every figure."""

import base64
import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

LIGHT = dict(
    ground="#FFFFFF",
    ink="#0C4A6E",
    text="#475569",
    quiet="#64748B",
    line="#CBD5E1",
    hair="#E2E8F0",
    fill="#E6F4FD",
    half="#BAE6FD",
    mark="#0EA5E9",
)
DARK = dict(
    ground="#0B1623",
    ink="#D3EAF8",
    text="#A9B8C9",
    quiet="#8494A8",
    line="#33465A",
    hair="#22334A",
    fill="#13283B",
    half="#1F5A7D",
    mark="#38BDF8",
)
# Both fonts: SIL Open Font License 1.1, texts in fonts/OFL-inter.txt and fonts/OFL-jetbrainsmono.txt.
HERE = Path(__file__).resolve().parent
F = {}  # (family, weight): the font, its characters, their widths, units per em
for fam, path in (("Inter", "fonts/inter-latin.woff2"), ("JetBrains Mono", "fonts/jetbrainsmono-latin.woff2")):
    for w in (400, 600):
        t = instancer.instantiateVariableFont(TTFont(HERE / path, recalcTimestamp=False), {"wght": w})
        F[fam, w] = (t, t.getBestCmap(), t["hmtx"], t["head"].unitsPerEm)


def width(s, size, w=400, fam="Inter", ls=0):
    """Width of a line of text in pixels, from the font itself."""
    _, cmap, hmtx, upm = F[fam, w]
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / upm + ls * len(s)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


class Fig:
    """One drawing: its size, its title and description for readers who do not see it, and its marks in order.

    Colours are named by role (ground, ink, text, quiet, line, hair, fill, half, mark), never by value.
    """

    def __init__(self, W, H, title, desc):
        self.W, self.H, self.t, self.d, self.b, self.used, self.wide = W, H, title, desc, [], {k: set() for k in F}, []

    def add(self, s):
        self.b.append(s)

    def text(self, x, y, s, size=13, w=400, c="text", fam="Inter", anchor="start", ls=0, maxw=None):
        """A line of text; returns where it ends. Text wider than maxw is remembered, and draw.py refuses the drawing."""
        tw = width(s, size, w, fam, ls)
        if maxw and tw > maxw + 0.5:
            self.wide.append(f"{tw:.0f} over {maxw}: {s}")
        self.used[fam, w] |= set(s)
        cls = {
            ("Inter", 400): "",
            ("Inter", 600): " b",
            ("JetBrains Mono", 400): " m",
            ("JetBrains Mono", 600): " m b",
        }[fam, w]
        a = "" if anchor == "start" else f' text-anchor="{anchor}"'
        l = f' letter-spacing="{ls}"' if ls else ""
        self.add(f'<text class="{c}{cls}" x="{x:g}" y="{y:g}" font-size="{size:g}"{a}{l}>{esc(s)}</text>')
        return x + tw

    def line(self, d, c="ink", w=1.25, extra=""):
        self.add(f'<path class="s-{c}" d="{d}" stroke-width="{w:g}"{extra}/>')

    def rect(self, x, y, w, h, c="fill", r=0, extra=""):
        self.add(f'<rect class="f-{c}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}"{extra}/>')

    def dot(self, x, y, r=3.25, c="ink"):
        self.add(f'<circle class="f-{c}" cx="{x:g}" cy="{y:g}" r="{r:g}"/>')

    def ring(self, x, y, r=3, c="ink", w=1.25):
        self.add(f'<circle class="f-ground s-{c}" cx="{x:g}" cy="{y:g}" r="{r:g}" stroke-width="{w}"/>')

    def arrow(self, x1, y, x2, c="ink", w=1.25):
        self.line(f"M{x1:g} {y:g}H{x2:g}M{x2 - 3.5:g} {y - 3.5:g}L{x2:g} {y:g}L{x2 - 3.5:g} {y + 3.5:g}", c, w)

    def tile(self, x, y, w, h, kind, name, det="", term="", k=1.0, maxw=None):
        """One worker: code is filled, a language model dashed, the search model (numbers, no text) both."""
        if term:
            self.text(x, y - 10 * k, term, 12.5 * k if k > 1 else 13, 400, "quiet")
        r = 8 * k
        if kind in ("code", "search"):
            self.rect(x, y, w, h, "fill", r)
        if kind != "code":
            c = "fill" if kind == "search" else "ground"
            lw = 1.2 if k < 1.4 else 2
            da = "4 3.5" if k < 1.4 else "7 6"
            self.add(
                f'<rect class="f-{c} s-text" x="{x + lw / 2:g}" y="{y + lw / 2:g}" width="{w - lw:g}" height="{h - lw:g}" rx="{r - lw / 2:g}" stroke-width="{lw:g}" stroke-dasharray="{da}"/>'
            )
        self.text(x + 14 * k, y + 24 * k, name, 15.5 * k if k < 1.4 else 26, 600, "ink")
        if det:
            self.text(x + 14 * k, y + 43.5 * k, det, 13.5 * k if k < 1.4 else 21, maxw=maxw or w - 20 * k)

    def svg(self, theme="light"):
        """The finished file. It carries only the characters it uses of each font, so it needs nothing from outside."""
        css = []
        for (fam, w), chars in self.used.items():
            if not chars:
                continue
            t = F[fam, w][0]
            buf = io.BytesIO()
            t.save(buf)
            buf.seek(0)
            t2 = TTFont(buf, recalcTimestamp=False)
            o = subset.Options()
            o.layout_features = ["ccmp", "locl", "kern"]
            o.flavor = "woff2"
            o.hinting = False
            s = subset.Subsetter(o)
            s.populate(unicodes=[ord(c) for c in chars])
            s.subset(t2)
            out = io.BytesIO()
            t2.flavor = "woff2"
            t2.save(out)
            css.append(
                f'@font-face{{font-family:"{fam}";font-weight:{w};src:url(data:font/woff2;base64,{base64.b64encode(out.getvalue()).decode()}) format("woff2")}}'
            )

        def colours(p):
            return "".join(f".{k}{{fill:{v}}}.f-{k}{{fill:{v}}}.s-{k}{{stroke:{v}}}" for k, v in p.items())

        base = 'text{font-family:"Inter",system-ui,sans-serif;font-weight:400}.m{font-family:"JetBrains Mono",ui-monospace,monospace}.b{font-weight:600}path{fill:none;stroke-linecap:round;stroke-linejoin:round}'
        c = colours(LIGHT if theme != "dark" else DARK)
        if theme == "auto":
            c += "@media (prefers-color-scheme:dark){" + colours(DARK) + "}"
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.W} {self.H}" width="{self.W}" height="{self.H}" role="img" aria-labelledby="t d">'
            f'<title id="t">{esc(self.t)}</title><desc id="d">{esc(self.d)}</desc><style>{"".join(css)}{base}{c}</style>'
            f'<rect class="f-ground" width="{self.W}" height="{self.H}"/>\n' + "\n".join(self.b) + "\n</svg>\n"
        )
