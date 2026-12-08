"""Draws the homepage stick figure (the AGU26 poster figure: same face, same strokes) as an inline SVG whose board is the menu,
and writes it into index.html between the FIGURE markers.  Usage:  python3 tools/make_figure.py
Geometry: the face of the poster figure (make_09_qr_figure_single.py, Leon's mixed face), proportions of Leon's homepage sketch
(face about 0.68 x the board height, elbows out, legs as an inverted V under the board)."""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def cr(pts, n=24):
    """Catmull-Rom curve through the points."""
    P = np.asarray(pts, float)
    if len(P) == 2:
        return np.linspace(P[0], P[1], 2)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=(i == len(P) - 3)):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


def loop(cx, cy, rx, ry, a0=120, a1=420, n=60):
    a = np.radians(np.linspace(a0, a1, n)); return np.c_[cx + rx * np.cos(a), cy + ry * np.sin(a)]


def M(s):
    return [(100 - x, y) for x, y in s]          # mirror: the face looks left, as on the poster


FACE = [cr(M([(17, 118), (19.5, 111), (22, 104)])), cr(M([(47, 120), (50.5, 112), (54, 105)])), cr(M([(76, 117), (80.5, 111), (83, 103)])),
        cr([(0, 87), (45, 88), (94, 88.4), (104, 85.5), (113, 78.5)], 16),
        np.asarray(M(loop(77.5, 76.7, 14.5, 13).tolist())), np.asarray(M(loop(24, 76.7, 14, 13).tolist())),
        np.asarray(cr([(57, 79.5), (51.5, 70), (46, 61)]).tolist() + cr([(46, 61), (52.5, 61), (59, 61)]).tolist()),
        cr([(51, 57), (51, 50.5), (51, 44)]),
        np.asarray(cr([(51, 44), (43.5, 43), (38.5, 37.5), (40.5, 31.5), (48, 28.5)], 14).tolist()
                   + cr([(48, 28.5), (56, 28.2), (62.5, 29.0), (66.5, 32.5)], 12).tolist())]
PUP = [(100 - 84.5, 80.5, 4.1), (100 - 31, 80.5, 3.9)]

# ---- layout (units, y up; flipped to SVG at the end)
B = 200.0                                     # board side
ELB = 30.0                                    # elbows stick out this far past the board
LEG = 52.0                                    # legs below the board
NECK = 12.0
S = 0.68 * B / 92.0                           # face scale: face height (92 units) = 0.68 board
PAD = 8.0
cx = PAD + ELB + B / 2
bb = LEG; bt = bb + B; chin = bt + NECK
fx0 = cx - 49.0 * S; fy0 = chin - 28.0 * S
face = [[(fx0 + x * S, fy0 + y * S) for x, y in s] for s in FACE]
pup = [(fx0 + x * S, fy0 + y * S, r * S) for x, y, r in PUP]
upper = [[(cx, bt - 14), (cx + sg * (B / 2 + ELB), bt - 0.36 * B)] for sg in (-1, 1)]            # behind the board
fore = [[(cx + sg * (B / 2 + ELB), bt - 0.36 * B), (cx + sg * (B / 2 - 6), bt - 0.56 * B)] for sg in (-1, 1)]   # in front
legs = [[(cx, bb + 14), (cx - 22, 0.0)], [(cx, bb + 14), (cx + 22, 0.0)]]
neck = [[(cx, bt), (cx, chin)]]
top = max(p[1] for f in face for p in f) + PAD
W = 2 * cx; H = top + PAD


def fy(y):
    return H - PAD - y


def path(pts):
    return "M" + " L".join(f"{x:.1f},{fy(y):.1f}" for x, y in pts)


svg = [f'<svg class="figure" viewBox="0 0 {W:.0f} {H:.0f}" role="group" aria-label="Leon holding a board with the menu">']
svg.append('<g class="ink" fill="none" stroke-linecap="round" stroke-linejoin="round">')
for s in upper + legs:
    svg.append(f'<path d="{path(s)}" stroke-width="3.4"/>')
svg.append(f'<rect class="board" x="{cx - B / 2:.1f}" y="{fy(bt):.1f}" width="{B:.0f}" height="{B:.0f}" stroke-width="2.8"/>')
for s in fore + neck:
    svg.append(f'<path d="{path(s)}" stroke-width="3.4"/>')
for s in face:
    svg.append(f'<path d="{path(s)}" stroke-width="3.8"/>')
svg.append('</g><g class="ink-fill">')
for x, y, r in pup:
    svg.append(f'<circle cx="{x:.1f}" cy="{fy(y):.1f}" r="{r:.1f}"/>')
svg.append('</g>')
import re
K = 1.2                                                    # scale of the traced handwriting on the board
xl = cx - B / 2 + 20
for i, (name, label, href) in enumerate([("research", "Research", "research.html"), ("cv", "CV", "cv.html"),
                                          ("contact", "Contact", "contact.html")]):
    t = (ROOT / "img" / "hand" / f"{name}.svg").read_text()
    w, h = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', t).groups())
    d = re.search(r' d="([^"]+)"', t).group(1)
    base = fy(bt - 62 - i * 56)                            # baseline of this line (SVG y): three words spread evenly over the board
    tx, ty = xl - 3 * K, base - (h - 3) * K                # the trace has 3 px padding round the ink
    svg.append(f'<a href="{href}" aria-label="{label}"><rect class="hit" x="{xl - 4:.1f}" y="{base - (h - 2) * K:.1f}" width="{w * K:.1f}" height="{h * K:.1f}"/>'
               f'<path class="hand" transform="translate({tx:.2f},{ty:.2f}) scale({K})" d="{d}"/></a>')
svg.append('</svg>')
block = "\n".join(svg)

idx = ROOT / "index.html"
html = idx.read_text()
a, b = "<!-- FIGURE START -->", "<!-- FIGURE END -->"
i, j = html.index(a) + len(a), html.index(b)
idx.write_text(html[:i] + "\n" + block + "\n" + html[j:])
print(f"figure {W:.0f} x {H:.0f} units written into index.html")
