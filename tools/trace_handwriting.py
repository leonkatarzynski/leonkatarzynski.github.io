"""Traces handwritten words from a photo/scan into clean vector SVGs (filled outlines of the pen strokes).
Usage:  python3 tools/trace_handwriting.py <image> <x0> <y0> <x1> <y1> <name1> <name2> ...
The crop box (pixels) must contain the words as separate lines, top to bottom, in the order of the names given.
Writes img/hand/<name>.svg (ink #242121, units = image pixels) and prints each word's size.
Method: grey image -> background/ink normalised -> 8x bicubic upsampling -> filled contour at half ink -> simplified paths."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
INK = "#242121"
UP = 8
LEVEL = float(__import__("os").environ.get("TRACE_LEVEL", 0.45))   # ink threshold of the outline; higher = thinner strokes


def rdp(P, eps):
    """Douglas-Peucker simplification of an open polyline."""
    if len(P) < 3:
        return P
    a, b = P[0], P[-1]; ab = b - a; n = np.hypot(*ab)
    d = np.abs(np.cross(ab, P - a)) / n if n > 0 else np.hypot(*(P - a).T)
    k = int(np.argmax(d))
    if d[k] > eps:
        return np.vstack([rdp(P[:k + 1], eps)[:-1], rdp(P[k:], eps)])
    return np.vstack([a, b])


def trace(gray, name, out_dir):
    bg = np.percentile(gray, 90); ink = np.percentile(gray, 0.5)
    v = np.clip((bg - gray) / max(bg - ink, 1e-6), 0, 1)                   # 0 = paper, 1 = ink
    v = np.pad(v, 3)
    z = ndimage.zoom(v, UP, order=3)
    fig, ax = plt.subplots()
    cs = ax.contourf(z, levels=[LEVEL, 10])
    paths = cs.get_paths(); plt.close(fig)
    d = []
    for p in paths:
        for poly in p.to_polygons(closed_only=True):
            if len(poly) < 4:
                continue
            q = rdp(poly[:-1], 0.6) / UP                                       # back to image pixels
            if len(q) < 3:
                continue
            d.append("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in q) + "Z")
    h, w = v.shape
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
           f'<path fill="{INK}" fill-rule="evenodd" d="{" ".join(d)}"/></svg>\n')
    (out_dir / f"{name}.svg").write_text(svg)
    return w, h, " ".join(d)


def main():
    img, x0, y0, x1, y1, *names = sys.argv[1:]
    x0, y0, x1, y1 = map(int, (x0, y0, x1, y1))
    a = mpimg.imread(img).astype(float)
    if a.max() > 1.5:
        a /= 255.0
    gray = a[..., :3].mean(axis=2) if a.ndim == 3 else a
    crop = gray[y0:y1, x0:x1]
    dark = (np.percentile(crop, 90) - crop) > 0.25                            # ink pixels
    rows = np.where(dark.any(axis=1))[0]
    groups = np.split(rows, np.where(np.diff(rows) > 2)[0] + 1)                # text lines = runs of inked rows
    groups = [g for g in groups if len(g) > 4]
    if len(groups) != len(names):
        sys.exit(f"found {len(groups)} lines, expected {len(names)}: rows {[ (g[0], g[-1]) for g in groups]}")
    out = ROOT / "img" / "hand"; out.mkdir(parents=True, exist_ok=True)
    for g, name in zip(groups, names):
        r0, r1 = g[0], g[-1] + 1
        cols = np.where(dark[r0:r1].any(axis=0))[0]
        c0, c1 = cols[0], cols[-1] + 1
        w, h, _ = trace(crop[r0:r1, c0:c1], name, out)
        print(f"{name:10s} {w} x {h} px  (image rows {y0 + r0}-{y0 + r1}, cols {x0 + c0}-{x0 + c1})")


if __name__ == "__main__":
    main()
