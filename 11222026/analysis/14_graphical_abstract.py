"""Graphical abstract (grayscale SVG, 180 x 90 mm): workflow from Biolog well to prediction.

The SVG is written by hand-placed primitives so every text stays editable and every panel is a
named group (<g id="panel-...">). Numbers in panel 4 are read from Table 2; the cross-organism
number in panel 5 from Table 3. The example molecule (benzoic acid, grows) is in the training set.

    ~/miniconda3/envs/substrate-gnn/bin/python analysis/14_graphical_abstract.py
Output: output/graphical_abstract/graphical_abstract.svg (PNG/PDF are rendered from it with
headless Chrome; see graphical_abstract_spec.md).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/graphical_abstract"
T2 = ROOT / "output/07_model_comparison/Table_2_model_performance.csv"
T3 = ROOT / "output/10_cross_organism/Table_3_cross_organism.csv"

W, H = 1800, 900  # viewBox units; 10 units = 1 mm at 180 x 90 mm
INK, BODY, LINE, MID, PANEL, WHITE = "#1a1a1a", "#4d4d4d", "#808080", "#bfbfbf", "#ececec", "#ffffff"
FONT = "Arial, Helvetica, sans-serif"
F_HEAD, F_LAB, F_SMALL = 30, 23, 21.5  # 8.5 pt, 6.5 pt, 6.1 pt at 180 mm wide

parts: list[str] = []


def add(s: str) -> None:
    parts.append(s)


def text(x, y, s, size=F_LAB, fill=INK, weight="normal", anchor="start", style="normal", family=FONT):
    add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" font-style="{style}" text-anchor="{anchor}">{s}</text>')


def it(s):  # italic tspan (species names)
    return f'<tspan font-style="italic">{s}</tspan>'


def line(x1, y1, x2, y2, stroke=LINE, w=1.5, dash=None, marker=False):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = ' marker-end="url(#arrow)"' if marker else ""
    add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
        f'stroke-width="{w}" stroke-linecap="round"{d}{m}/>')


def rect(x, y, w, h, fill=WHITE, stroke="none", sw=1.5, rx=0, extra=""):
    add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')


def circle(cx, cy, r, fill=WHITE, stroke="none", sw=1.5):
    add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def arrow(x1, y, x2):
    line(x1, y, x2 - 2, y, stroke=LINE, w=3, marker=True)


def panel(x, y, w, h, num, title):
    rect(x, y, w, h, fill=PANEL, rx=16)
    circle(x + 34, y + 36, 17, fill=INK)
    text(x + 34, y + 44, str(num), size=22, fill=WHITE, weight="bold", anchor="middle")
    text(x + 62, y + 46, title, size=F_HEAD, weight="bold")


def r_split():  # random-split marker: light disk
    return dict(r=9, fill=MID, stroke=BODY, sw=1.5)


def benzoate(cx, cy, s=1.0, stroke=INK, w=2.2, show_charge=True):
    """Skeletal benzoate (pH 7 species): ring + carboxylate, ring centre (cx, cy)."""
    v = [(cx + s * 26 * math.cos(math.radians(a)), cy + s * 26 * math.sin(math.radians(a)))
         for a in (0, 60, 120, 180, 240, 300)]
    for i in range(6):
        line(*v[i], *v[(i + 1) % 6], stroke=stroke, w=w)
    for i in (1, 3, 5):  # inner lines of the alternating double bonds
        a, b = v[i], v[(i + 1) % 6]
        sh = lambda p: (cx + 0.72 * (p[0] - cx), cy + 0.72 * (p[1] - cy))  # noqa: E731
        line(*sh(a), *sh(b), stroke=stroke, w=w)
    c = (cx + s * 52, cy)
    line(*v[0], *c, stroke=stroke, w=w)
    o1, o2 = (cx + s * 66, cy - s * 22), (cx + s * 66, cy + s * 22)
    for o, dbl in ((o1, True), (o2, False)):
        ex, ey = c[0] + 0.66 * (o[0] - c[0]), c[1] + 0.66 * (o[1] - c[1])
        if dbl:  # two parallel lines, offset perpendicular to the bond
            dx, dy = ex - c[0], ey - c[1]
            n = math.hypot(dx, dy)
            px, py = -dy / n * 3.2 * s, dx / n * 3.2 * s
            line(c[0] + px, c[1] + py, ex + px, ey + py, stroke=stroke, w=w)
            line(c[0] - px, c[1] - py, ex - px, ey - py, stroke=stroke, w=w)
        else:
            line(*c, ex, ey, stroke=stroke, w=w)
        text(o[0] + 1, o[1] + 7 * s, "O", size=F_SMALL, fill=stroke, anchor="middle")
    if show_charge:
        text(o2[0] + 9, o2[1] - 1 * s, "−", size=F_SMALL, fill=stroke, anchor="start")


def benzoate_graph(cx, cy, s=1.0):
    """Benzoate as a molecular graph: atoms = nodes, bonds = edges, with two message arrows."""
    ring = [(cx + s * 30 * math.cos(math.radians(a)), cy + s * 30 * math.sin(math.radians(a)))
            for a in (0, 60, 120, 180, 240, 300)]
    c = (cx + s * 62, cy)
    o1, o2 = (cx + s * 80, cy - s * 26), (cx + s * 80, cy + s * 26)
    edges = [(ring[i], ring[(i + 1) % 6]) for i in range(6)] + [(ring[0], c), (c, o1), (c, o2)]
    for a, b in edges:
        line(*a, *b, stroke=BODY, w=2.2)
    for p in ring + [c]:
        circle(*p, 8.5, fill=WHITE, stroke=INK, sw=2)
    for p in (o1, o2):
        circle(*p, 8.5, fill=LINE, stroke=INK, sw=2)
    # message-passing arrows (curved), pointing into the carboxyl carbon and a ring atom
    add(f'<path d="M {o1[0]-6:.1f} {o1[1]+14:.1f} Q {c[0]+18:.1f} {c[1]-22:.1f} {c[0]+9:.1f} {c[1]-9:.1f}" '
        f'fill="none" stroke="{INK}" stroke-width="1.6" marker-end="url(#arrow-sm)"/>')
    add(f'<path d="M {ring[2][0]+16:.1f} {ring[2][1]+4:.1f} Q {ring[1][0]-2:.1f} {ring[1][1]+18:.1f} '
        f'{ring[1][0]-8:.1f} {ring[1][1]+6:.1f}" fill="none" stroke="{INK}" stroke-width="1.6" '
        f'marker-end="url(#arrow-sm)"/>')


def main() -> None:
    t2 = pd.read_csv(T2)
    t3 = pd.read_csv(T3)
    auroc = lambda m, s: float(t2[(t2.Model == m) & (t2.Split == s)]["AUROC (95% CI)"].iloc[0].split()[0])  # noqa: E731
    best_x = max(float(v.split()[0]) for m in ("Chemprop (graph)", "Chemprop + RDKit 2D")
                 for v in t3[t3.Model == m]["Random split AUROC (95% CI)"])

    add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="180mm" height="90mm">')
    add("<title>Graphical abstract: predicting microbial growth substrates from chemical structure</title>")
    add(f"""<defs>
  <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
    <path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>
  <marker id="arrow-sm" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4.5" markerHeight="4.5" orient="auto">
    <path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker>
  <pattern id="hatch" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(45)">
    <rect width="7" height="7" fill="{MID}"/><line x1="0" y1="0" x2="0" y2="7" stroke="{BODY}" stroke-width="2.4"/></pattern>
</defs>""")
    rect(0, 0, W, H, fill=WHITE)

    PY, PH = 20, 585  # top row of panels
    # ---------------- panel 1: growth data ----------------
    x0 = 20
    add('<g id="panel-1-growth-data">')
    panel(x0, PY, 330, PH, 1, "Growth data")
    text(x0 + 30, 102, "Biolog phenotype plates", size=F_SMALL, fill=BODY)
    rect(x0 + 30, 116, 270, 200, fill=WHITE, stroke=LINE, rx=12)
    rng = np.random.default_rng(7)
    grow = rng.random((8, 12)) < 0.5
    for r in range(8):
        for c in range(12):
            cx, cy = x0 + 45 + c * (240 / 11), 131 + r * (170 / 7)
            circle(cx, cy, 8, fill=BODY if grow[r, c] else WHITE, stroke="none" if grow[r, c] else LINE, sw=1.3)
    hx, hy = x0 + 45 + 3 * (240 / 11), 131 + 2 * (170 / 7)
    circle(hx, hy, 13, fill="none", stroke=INK, sw=2.2)  # the example well
    circle(x0 + 42, 345, 8, fill=BODY)
    text(x0 + 57, 352, "grows", size=F_SMALL, fill=BODY)
    circle(x0 + 150, 345, 8, fill=WHITE, stroke=LINE, sw=1.3)
    text(x0 + 165, 352, "no growth", size=F_SMALL, fill=BODY)
    text(x0 + 30, 405, f'{it("P. putida")} KT2440', size=26, weight="bold")
    text(x0 + 30, 437, "226 compounds · 112 grow", size=F_LAB, fill=BODY)
    line(x0 + 30, 463, x0 + 300, 463, stroke=MID, w=1.2)
    text(x0 + 30, 497, "Well name → structure", size=F_SMALL, fill=BODY)
    rect(x0 + 30, 512, 150, 34, fill=WHITE, stroke=MID, rx=8)
    text(x0 + 105, 535, "benzoic acid", size=F_SMALL, anchor="middle")
    line(x0 + 105, 548, x0 + 105, 558, stroke=LINE, w=2, marker=True)
    text(x0 + 30, 586, "SMILES: O=C(O)c1ccccc1", size=F_SMALL, fill=INK)
    add("</g>")
    arrow(356, 312, 386)

    # ---------------- panel 2: representations ----------------
    x0 = 390
    add('<g id="panel-2-representations">')
    panel(x0, PY, 470, PH, 2, "Represent each molecule")
    text(x0 + 22, 100, '<tspan font-weight="bold">3D quantum chemistry</tspan> · MORFEUS', size=F_SMALL)
    rect(x0 + 20, 112, 430, 225, fill=WHITE, stroke=MID, rx=10)
    benzoate(x0 + 72, 205, s=0.9)
    text(x0 + 92, 302, "pH 7 species", size=F_SMALL, anchor="middle")
    text(x0 + 92, 326, "(benzoate)", size=F_SMALL, fill=BODY, anchor="middle")
    arrow(x0 + 160, 205, x0 + 182)
    # conformer energy ladder with the 10 kcal/mol window
    ax = x0 + 200
    line(ax, 150, ax, 268, stroke=BODY, w=1.6)
    text(ax - 6, 152, "E", size=F_SMALL, fill=BODY, anchor="end", style="italic")
    for yv, inside in ((262, True), (252, True), (240, True), (224, True), (206, True), (178, False), (160, False)):
        line(ax + 10, yv, ax + 62, yv, stroke=INK if inside else MID, w=2.4 if inside else 1.6, dash=None if inside else "4 4")
    line(ax + 72, 262, ax + 72, 200, stroke=BODY, w=1.4)
    line(ax + 66, 262, ax + 72, 262, stroke=BODY, w=1.4)
    line(ax + 66, 200, ax + 72, 200, stroke=BODY, w=1.4)
    text(x0 + 240, 302, "GFN2-xTB", size=F_SMALL, anchor="middle")
    text(x0 + 240, 326, "conformers", size=F_SMALL, fill=BODY, anchor="middle")
    arrow(x0 + 300, 205, x0 + 322)
    heights = [62, 38, 80, 50, 70, 28, 56, 44, 74, 34]
    for i, h in enumerate(heights):
        rect(x0 + 332 + i * 10.5, 262 - h, 7, h, fill=LINE if i % 2 else BODY)
    line(x0 + 328, 263, x0 + 442, 263, stroke=BODY, w=1.4)
    text(x0 + 385, 302, "39 features", size=F_SMALL, anchor="middle")
    text(x0 + 385, 326, "(Boltzmann)", size=F_SMALL, fill=BODY, anchor="middle")

    text(x0 + 22, 375, '<tspan font-weight="bold">2D molecular graph</tspan> · Chemprop', size=F_SMALL)
    rect(x0 + 20, 387, 430, 208, fill=WHITE, stroke=MID, rx=10)
    benzoate_graph(x0 + 88, 470, s=1.0)
    text(x0 + 110, 556, "message", size=F_SMALL, anchor="middle")
    text(x0 + 110, 580, "passing", size=F_SMALL, anchor="middle")
    arrow(x0 + 200, 470, x0 + 232)
    for i, g in enumerate([INK, LINE, BODY, MID, INK, BODY, MID, LINE]):  # learned vector
        rect(x0 + 252, 418 + i * 13.5, 22, 12, fill=g, stroke=BODY, sw=0.8)
    text(x0 + 263, 556, "learned", size=F_SMALL, anchor="middle")
    text(x0 + 263, 580, "features", size=F_SMALL, anchor="middle")
    text(x0 + 312, 480, "+", size=34, fill=BODY, anchor="middle")
    for i, h in enumerate([44, 24, 58, 32, 50]):
        rect(x0 + 345 + i * 13, 510 - h, 9, h, fill=MID, stroke=BODY, sw=0.8)
    text(x0 + 378, 556, "RDKit 2D", size=F_SMALL, anchor="middle")
    text(x0 + 378, 580, "(optional)", size=F_SMALL, fill=BODY, anchor="middle")
    add("</g>")
    arrow(866, 312, 896)

    # ---------------- panel 3: train and test ----------------
    x0 = 900
    add('<g id="panel-3-train-and-test">')
    panel(x0, PY, 450, PH, 3, "Train and test")
    for bx, bw, title, items in ((x0 + 20, 195, "Descriptors", ("SVM", "Random forest", "AutoML")),
                                 (x0 + 235, 195, "Graph", ("Chemprop", "Chemprop + RDKit"))):
        rect(bx, 80, bw, 165, fill=WHITE, stroke=MID, rx=10)
        text(bx + bw / 2, 110, title, size=F_SMALL, weight="bold", anchor="middle")
        line(bx + 14, 122, bx + bw - 14, 122, stroke=MID, w=1.2)
        for k, s in enumerate(items):
            text(bx + bw / 2, 153 + k * 32, s, size=F_SMALL, anchor="middle")
    text(x0 + 225, 280, "5 × 5 repeated cross-validation", size=F_SMALL, anchor="middle", weight="bold")
    circle(x0 + 143, 300, 7, fill=WHITE, stroke=BODY)
    text(x0 + 156, 307, "train", size=F_SMALL, fill=BODY)
    circle(x0 + 240, 300, 7, fill=INK)
    text(x0 + 253, 307, "test", size=F_SMALL, fill=BODY)
    offs = [(0, 0), (-17, -9), (15, -12), (-11, 15), (16, 11)]
    cents = [(52, 52), (152, 46), (57, 135), (150, 128)]
    for k, (bx, kind) in enumerate(((x0 + 20, "random"), (x0 + 230, "cluster"))):
        rect(bx, 318, 200, 262, fill=WHITE, stroke=MID, rx=10)
        test_pts = {(0, 1), (1, 3), (2, 0), (3, 4), (2, 4)} if kind == "random" else {(3, j) for j in range(5)}
        for ci, (ccx, ccy) in enumerate(cents):
            ex, ey = bx + ccx, 318 + 10 + ccy
            held = kind == "cluster" and ci == 3
            add(f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="33" ry="29" fill="{"url(#hatch)" if held else "none"}" '
                f'fill-opacity="{0.55 if held else 1}" stroke="{INK if held else MID}" stroke-width="{1.8 if held else 1.2}" '
                f'stroke-dasharray="5 4"/>')
            for j, (dx, dy) in enumerate(offs):
                t = (ci, j) in test_pts
                circle(ex + dx, ey + dy, 7, fill=INK if t else WHITE, stroke=INK if t else BODY, sw=1.5)
        if kind == "random":
            circle(bx + 40, 520, **r_split())
            text(bx + 56, 527, "Random split", size=F_SMALL)
            text(bx + 100, 555, "mixed chemotypes", size=F_SMALL, fill=BODY, anchor="middle")
        else:
            circle(bx + 42, 520, 6.5, fill=INK)
            text(bx + 58, 527, "Cluster split", size=F_SMALL)
            text(bx + 100, 555, "unseen chemotypes", size=F_SMALL, fill=BODY, anchor="middle")
    add("</g>")
    arrow(1356, 312, 1386)

    # ---------------- panel 4: result ----------------
    x0 = 1390
    add('<g id="panel-4-result">')
    panel(x0, PY, 390, PH, 4, f'Result · {it("P. putida")}')
    circle(x0 + 34, 95, **r_split())
    text(x0 + 52, 102, "Random split", size=F_SMALL, fill=BODY)
    circle(x0 + 34, 125, 6.5, fill=INK)
    text(x0 + 52, 132, "Tanimoto-cluster split", size=F_SMALL, fill=BODY)
    rows = [("SVM", "SVM (MORFEUS)", 172), ("RF", "Random forest (MORFEUS)", 210), ("AutoML", "AutoML (MORFEUS)", 248),
            ("Chemprop", "Chemprop (graph)", 302), ("+ RDKit 2D", "Chemprop + RDKit 2D", 340)]
    xa, xb, lo, hi = x0 + 160, x0 + 362, 0.65, 0.90
    sx = lambda v: xa + (v - lo) / (hi - lo) * (xb - xa)  # noqa: E731
    for v in (0.7, 0.8, 0.9):
        line(sx(v), 150, sx(v), 368, stroke=MID, w=1, dash="3 4")
    line(x0 + 20, 275, x0 + 370, 275, stroke=MID, w=1)
    for lab, m, y in rows:
        a, b = auroc(m, "Random split"), auroc(m, "Tanimoto-cluster split")
        text(xa - 12, y + 7, lab, size=F_SMALL, anchor="end")
        line(sx(a), y, sx(b), y, stroke=LINE, w=3)
        circle(sx(a), y, **r_split())
        circle(sx(b), y, 6.5, fill=INK)
    line(xa, 368, xb, 368, stroke=BODY, w=1.4)
    for v in (0.7, 0.8, 0.9):
        line(sx(v), 368, sx(v), 375, stroke=BODY, w=1.4)
        text(sx(v), 398, f"{v:.1f}", size=F_SMALL, fill=BODY, anchor="middle")
    text((xa + xb) / 2, 426, "AUROC", size=F_SMALL, fill=BODY, anchor="middle")
    drops = [auroc(m, "Random split") - auroc(m, "Tanimoto-cluster split") for _, m, _ in rows[:3]]
    text(x0 + 24, 485, "Graph models keep their", size=25, weight="bold")
    text(x0 + 24, 515, "accuracy on unseen", size=25, weight="bold")
    text(x0 + 24, 545, "chemotypes", size=25, weight="bold")
    text(x0 + 24, 580, f"Descriptor models lose {min(drops):.2f}–{max(drops):.2f}", size=F_SMALL, fill=BODY)
    add("</g>")

    # ---------------- band 5: other organisms ----------------
    by = 630
    add('<g id="panel-5-other-organisms">')
    rect(20, by, 1760, 250, fill=PANEL, rx=16)
    circle(54, by + 36, 17, fill=INK)
    text(54, by + 44, "5", size=22, fill=WHITE, weight="bold", anchor="middle")
    text(82, by + 46, "Same pipeline, other organisms", size=F_HEAD, weight="bold")
    # yeast (budding cell) and E. coli (rod with flagellum)
    add(f'<ellipse cx="95" cy="{by+140}" rx="38" ry="32" fill="{MID}" stroke="{BODY}" stroke-width="2"/>')
    add(f'<ellipse cx="136" cy="{by+108}" rx="16" ry="14" fill="{MID}" stroke="{BODY}" stroke-width="2"/>')
    circle(88, by + 142, 10, fill=LINE, stroke=BODY, sw=1.2)
    rect(170, by + 122, 100, 40, fill=WHITE, stroke=BODY, sw=2, rx=20)
    add(f'<path d="M 270 {by+142} q 10 -12 20 0 t 20 0 t 20 0" fill="none" stroke="{BODY}" stroke-width="1.8"/>')
    text(345, by + 105, f'{it("S. cerevisiae")} S288c', size=F_LAB, weight="bold")
    text(345, by + 137, f'{it("E. coli")} Nissle 1917', size=F_LAB, weight="bold")
    text(345, by + 177, "New input: growth calls only", size=F_SMALL, fill=BODY)
    text(345, by + 207, "Descriptors reused per compound", size=F_SMALL, fill=BODY)
    arrow(715, by + 140, 765)
    text(790, by + 135, "AUROC up to", size=24, fill=INK)
    text(950, by + 140, f"{best_x:.2f}", size=58, fill=INK, weight="bold")
    text(790, by + 177, "Best model: Chemprop, both organisms", size=F_SMALL, fill=BODY)
    text(790, by + 207, "Plate-only baseline as control", size=F_SMALL, fill=BODY)
    arrow(1235, by + 140, 1285)
    for i, (blen, g) in enumerate(zip((150, 122, 94, 66, 40), (INK, BODY, LINE, MID, MID))):
        yy = by + 85 + i * 30
        circle(1312, yy, 7, fill=WHITE, stroke=BODY)
        rect(1328, yy - 8, blen, 16, fill=g, rx=3)
    text(1500, by + 105, "Rank new compounds", size=24, weight="bold")
    text(1500, by + 137, "before bench work", size=24, weight="bold")
    text(1500, by + 177, "rhizosphere exudates,", size=F_SMALL, fill=BODY)
    text(1500, by + 207, "waste-stream compounds", size=F_SMALL, fill=BODY)
    add("</g>")
    add("</svg>")

    svg = "\n".join(parts) + "\n"
    cols = set(re.findall(r"#([0-9a-fA-F]{6})\b", svg))
    assert all(c[0:2] == c[2:4] == c[4:6] for c in cols), f"non-gray colour in SVG: {cols}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "graphical_abstract.svg").write_text(svg)
    print(f"wrote {OUT / 'graphical_abstract.svg'}; grays: {sorted(cols)}; best cross-organism AUROC {best_x:.2f}")


if __name__ == "__main__":
    main()
