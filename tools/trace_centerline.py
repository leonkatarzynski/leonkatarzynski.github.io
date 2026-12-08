"""Traces a handwritten word from a small photo/scan as thin CENTRE LINES (stroked SVG paths), not filled outlines.
Used for the name, whose source (the 360 px drawing) is too coarse for trace_handwriting.py: there the ink is only
~2 px wide, so a filled outline comes out bold and blobby.  Needs numpy, scipy, pillow and scikit-image, e.g.
    uv venv /tmp/hand-venv && uv pip install -p /tmp/hand-venv numpy scipy pillow scikit-image

Usage:  <venv>/bin/python tools/trace_centerline.py <image> <x0> <y0> <x1> <y1> [out.svg]
        (the name: ... trace_centerline.py 6.jpg 35 60 140 88 -> img/hand/name.svg, the 360 px drawing of 2026-12)
The hand corrections below (CUTS, DOTS, ADD) are in image pixels of that drawing; clear them for any other source.

Method: grey image -> ink 0..1 -> 8x bicubic upsampling + light blur -> threshold -> a few hand-placed cuts where
letters touch at this resolution (CUTS) -> skeleton -> graph of strokes -> spurs pruned -> strokes continued straight
through junctions -> Gaussian smoothing along each stroke -> round-capped stroked paths; dots (i, period) as small discs.
Units of the SVG = image pixels, origin 3 px left of / above the ink (same viewBox convention as trace_handwriting.py)."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.morphology import skeletonize

ROOT = Path(__file__).resolve().parents[1]
INK = "#242121"
UP = 8                 # upsampling factor
LEVEL = 0.42           # ink threshold of the mask that is skeletonised
BLUR = 1.2             # Gaussian blur of the upsampled ink (upsampled px)
SPUR = 1.0             # side branches shorter than this (image px) are dropped
SMOOTH = 0.45          # Gaussian smoothing of the centre lines (image px along the line)
STROKE = 0.70          # stroke width (image px); x3 on screen at 300 px wide = the menu words' ~2 px strokes
DOT_R = 0.52           # radius of the i dot and the period (image px)
EXT = 0.45             # free stroke ends are extended this far (the skeleton stops about half a pen width short)
SNAP = 0.7             # stroke ends closer than this to another stroke are joined onto it
PAD = 3

# Hand corrections for the name (image px).  At 360 px the period touches the S and the top of the s touches the k:
# each cut clears the mask within r of the segment (x1, y1)-(x2, y2)
CUTS = [(76.55, 75.75, 76.55, 75.75, 0.95),    # the period after "S": cut off from the S, drawn as a dot (DOTS)
        (126.95, 69.6, 126.3, 72.6, 0.22),     # top end of the "s" in -nski touching the stem of the "k"
        (59.05, 73.6, 59.05, 75.8, 0.22),      # "o" and "n" of Leon touching
        (121.95, 74.3, 121.95, 76.2, 0.22)]    # "n" and "s" of -nski touching
DOTS = [(76.45, 75.85)]            # the period (the i dot is found automatically)
ADD = [[(93.25, 72.7), (92.35, 72.95)]]   # left arm of the "t" crossbar: 1 px of ink, too short to survive as a branch


def ink_map(gray):
    bg = np.percentile(gray, 90); ink = np.percentile(gray, 0.5)
    return np.clip((bg - gray) / max(bg - ink, 1e-6), 0, 1)


def neighbours(p, S):
    y, x = p
    return [(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
            if (dy or dx) and 0 <= y + dy < S.shape[0] and 0 <= x + dx < S.shape[1] and S[y + dy, x + dx]]


def skeleton_graph(S):
    """Nodes = endpoints and junction clusters; edges = pixel chains between them; closed loops without nodes too."""
    deg = ndimage.convolve(S.astype(int), np.ones((3, 3), int), mode="constant") - 1
    deg[~S] = 0
    nodepix = S & (deg != 2)
    lab, n = ndimage.label(nodepix, structure=np.ones((3, 3)))
    centre = {i: np.array(ndimage.center_of_mass(nodepix, lab, i)) for i in range(1, n + 1)}
    edges, seen = [], np.zeros_like(S)
    for i in range(1, n + 1):
        for p in zip(*np.where(lab == i)):
            for q in neighbours(p, S):
                if lab[q] == i or seen[q]:
                    continue
                if lab[q]:                                   # two nodes touching directly
                    if i < lab[q]:
                        edges.append([i, lab[q], [centre[i], centre[lab[q]]]])
                    continue
                path, prev, cur = [centre[i]], p, q
                while True:
                    seen[cur] = True; path.append(np.array(cur, float))
                    nxt = [r for r in neighbours(cur, S) if r != prev and not seen[r]]
                    ends = [r for r in nxt if lab[r] and (len(path) > 2 or lab[r] != i)]
                    if ends:
                        j = lab[ends[0]]; path.append(centre[j]); break
                    nxt = [r for r in nxt if not lab[r]]
                    if not nxt:
                        j = None; break
                    prev, cur = cur, nxt[0]
                if j is not None:
                    edges.append([i, j, path])
    rest = S & ~nodepix & ~seen                                # isolated closed loops
    while rest.any():
        p = tuple(np.argwhere(rest)[0]); path, prev, cur = [], None, p
        while True:
            rest[cur] = False; path.append(np.array(cur, float))
            nxt = [r for r in neighbours(cur, S) if r != prev and rest[r]]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
        path.append(path[0]); edges.append([None, None, path])
    return edges


def prune(edges, spur):
    """Drop short branches that end in a free tip (skeleton spurs), repeatedly."""
    while True:
        deg = {}
        for a, b, _ in edges:
            for k in (a, b):
                if k is not None:
                    deg[k] = deg.get(k, 0) + 1
        L = lambda P: np.sum(np.hypot(*np.diff(np.array(P), axis=0).T))
        drop = [e for e in edges if e[0] is not None and (deg[e[0]] == 1) != (deg[e[1]] == 1)
                and L(e[2]) < spur]
        if not drop:
            break
        edges = [e for e in edges if not any(e is d for d in drop)]
    return edges


def chains(edges):
    """Join edges into long strokes: through degree-2 nodes always, through junctions along the straightest pair."""
    def tangent(P, k=6):
        P = np.array(P); d = P[min(k, len(P) - 1)] - P[0]
        return d / (np.hypot(*d) + 1e-9)
    at = {}
    for idx, (a, b, P) in enumerate(edges):
        if a is not None:
            at.setdefault(a, []).append((idx, 0)); at.setdefault(b, []).append((idx, 1))
    link = {}                                                  # (edge, end) -> (edge, end) continued through a node
    for node, ends in at.items():
        free = list(ends)
        while len(free) >= 2:
            best = None
            for i in range(len(free)):
                for j in range(i + 1, len(free)):
                    (e1, s1), (e2, s2) = free[i], free[j]
                    if e1 == e2:
                        continue
                    P1 = edges[e1][2] if s1 == 0 else edges[e1][2][::-1]
                    P2 = edges[e2][2] if s2 == 0 else edges[e2][2][::-1]
                    c = np.dot(tangent(P1), tangent(P2))           # -1 = straight through
                    if best is None or c < best[0]:
                        best = (c, i, j)
            if best is None or (len(free) > 2 and best[0] > -0.5) or (len(free) == 2 and len(ends) > 2 and best[0] > -0.5):
                break
            _, i, j = best
            link[free[i]] = free[j]; link[free[j]] = free[i]
            free = [f for k, f in enumerate(free) if k not in (i, j)]
    used, strokes = set(), []
    for idx in range(len(edges)):
        if idx in used:
            continue
        if edges[idx][0] is None:                                  # closed loop without nodes
            used.add(idx); strokes.append((np.array(edges[idx][2]), True)); continue
        e, s, closed = idx, 0, False                               # walk back to the start of the chain
        while (e, s) in link:
            e2, s2 = link[(e, s)]
            e, s = e2, 1 - s2
            if e == idx:
                closed = True; break
        pts, cur = [], (e, s)
        while True:
            e, s = cur; used.add(e)
            P = edges[e][2] if s == 0 else edges[e][2][::-1]
            pts.extend(P if not pts else P[1:])
            nxt = link.get((e, 1 - s))
            if nxt is None or nxt[0] in used:
                break
            cur = nxt
        strokes.append((np.array(pts), closed and np.allclose(pts[0], pts[-1])))
    return strokes


def smooth(P, sigma, closed):
    if len(P) < 4:
        return P
    if closed:
        return ndimage.gaussian_filter1d(P[:-1], sigma, axis=0, mode="wrap")[np.r_[0:len(P) - 1, 0]]
    k = int(4 * sigma) + 1
    ext = np.vstack([2 * P[0] - P[k:0:-1], P, 2 * P[-1] - P[-2:-k - 2:-1]])   # point-reflection keeps the ends fixed
    Q = ndimage.gaussian_filter1d(ext, sigma, axis=0)[k:k + len(P)]
    Q[0], Q[-1] = P[0], P[-1]
    return Q


def resample(P, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if d[-1] < step:
        return P[[0, -1]]
    t = np.linspace(0, d[-1], int(np.ceil(d[-1] / step)) + 1)
    return np.c_[np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])]


def rdp(P, eps):
    if len(P) < 3:
        return P
    a, b = P[0], P[-1]; ab = b - a; n = np.hypot(*ab)
    d = np.abs(ab[0] * (P[:, 1] - a[1]) - ab[1] * (P[:, 0] - a[0])) / n if n > 0 else np.hypot(*(P - a).T)
    k = int(np.argmax(d))
    if d[k] > eps:
        return np.vstack([rdp(P[:k + 1], eps)[:-1], rdp(P[k:], eps)])
    return np.vstack([a, b])


def trace(gray, ox, oy):
    """gray = crop of the word; (ox, oy) = image position of crop pixel (0, 0).  Returns strokes and dots in image px."""
    v = ink_map(gray)
    z = ndimage.gaussian_filter(ndimage.zoom(v, UP, order=3, grid_mode=True, mode="grid-constant"), BLUR)
    yy, xx = (np.mgrid[0:z.shape[0], 0:z.shape[1]] + 0.5) / UP - 0.5            # crop pixel-centre coordinates
    m = z > LEVEL
    for ax_, ay_, bx_, by_, r in CUTS:
        px, py, dx, dy = xx + ox - ax_, yy + oy - ay_, bx_ - ax_, by_ - ay_
        t = np.clip((px * dx + py * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        m &= np.hypot(px - t * dx, py - t * dy) > r
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    dots, keep = [], np.zeros_like(m)
    for i in range(1, n + 1):
        comp = lab == i
        h, w = np.ptp(np.where(comp)[0]) / UP, np.ptp(np.where(comp)[1]) / UP
        if comp.sum() < 4 * UP * UP and max(h, w) < 2.6:          # a dot (the i dot): centre of its ink
            wgt = z * comp
            dots.append((float((wgt * xx).sum() / wgt.sum() + ox), float((wgt * yy).sum() / wgt.sum() + oy)))
            continue
        if comp.sum() >= 2 * UP * UP:
            keep |= comp
    for cx, cy in DOTS:
        if cx - ox > 0 and cy - oy > 0 and cx - ox < gray.shape[1] and cy - oy < gray.shape[0]:
            dots.append((cx, cy))
    S = skeletonize(keep)
    edges = prune(skeleton_graph(S), SPUR * UP)
    strokes = []
    for P, closed in chains(edges):
        P = (P[:, ::-1] + 0.5) / UP - 0.5 + (ox, oy)                 # (row, col) upsampled -> (x, y) image px
        P = resample(P, 1 / UP)
        P = smooth(P, SMOOTH * UP, closed)
        strokes.append((P, closed))
    strokes += [(resample(np.array(A, float), 1 / UP), False) for A in ADD if ox < A[0][0] < ox + gray.shape[1]]
    strokes = finish_ends(strokes)
    return [(rdp(P, 0.02), c) for P, c in strokes], dots


def seg_nearest(q, P):
    """Nearest point to q on polyline P and its distance."""
    a, b = P[:-1], P[1:]; ab = b - a
    t = np.clip(((q - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    c = a + t[:, None] * ab; d = np.hypot(*(c - q).T); k = int(np.argmin(d))
    return c[k], d[k]


def finish_ends(strokes):
    """Ends that touch another stroke are snapped onto it (smoothing moved the junctions a little);
    free ends are extended along their direction by EXT."""
    out = [(P.copy(), c) for P, c in strokes]
    for i, (P, closed) in enumerate(out):
        if closed or len(P) < 2:
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        for end in (0, -1):
            q = P[end]
            far = s > 1.5 if end == 0 else s < s[-1] - 1.5            # own stroke, away from this end
            best, bd = None, SNAP
            for j, (Q, _) in enumerate(out):
                R = Q[far] if j == i else Q
                if len(R) < 2:
                    continue
                c, d = seg_nearest(q, R)
                if d < bd:
                    best, bd = c, d
            if best is not None:
                P[end] = best
            elif s[-1] > 0.3:
                k = np.searchsorted(s, min(0.6, s[-1])) if end == 0 else np.searchsorted(s, s[-1] - min(0.6, s[-1]))
                d = P[end] - P[k]; d /= np.hypot(*d) + 1e-12
                if end == 0:
                    out[i] = (P := np.vstack([P[0] + EXT * d, P]), closed)
                else:
                    out[i] = (P := np.vstack([P, P[-1] + EXT * d]), closed)
                s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    return out


def to_svg(strokes, dots, x0, y0, w, h):
    d = []
    for P, closed in strokes:
        Q = P - (x0, y0)
        d.append("M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in Q) + ("Z" if closed else ""))
    circles = "".join(f'<circle cx="{x - x0:.2f}" cy="{y - y0:.2f}" r="{DOT_R}"/>' for x, y in dots)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<path fill="none" stroke="{INK}" stroke-width="{STROKE}" stroke-linecap="round" stroke-linejoin="round" '
            f'd="{" ".join(d)}"/><g fill="{INK}">{circles}</g></svg>\n')


def main():
    img, x0, y0, x1, y1, *out = sys.argv[1:]
    x0, y0, x1, y1 = map(int, (x0, y0, x1, y1))
    a = np.asarray(Image.open(img).convert("L"), float) / 255
    crop = a[y0:y1, x0:x1]
    dark = (np.percentile(crop, 90) - crop) > 0.25                              # ink pixels -> tight box of the word
    rows, cols = np.where(dark.any(axis=1))[0], np.where(dark.any(axis=0))[0]
    r0, r1, c0, c1 = y0 + rows[0], y0 + rows[-1] + 1, x0 + cols[0], x0 + cols[-1] + 1
    strokes, dots = trace(a[r0 - PAD:r1 + PAD, c0 - PAD:c1 + PAD], c0 - PAD, r0 - PAD)
    w, h = c1 - c0 + 2 * PAD, r1 - r0 + 2 * PAD
    path = Path(out[0]) if out else ROOT / "img" / "hand" / "name.svg"
    path.write_text(to_svg(strokes, dots, c0 - PAD, r0 - PAD, w, h))
    print(f"{path.name}: {w} x {h} px (image rows {r0}-{r1}, cols {c0}-{c1}), {len(strokes)} strokes, {len(dots)} dots")


if __name__ == "__main__":
    main()
