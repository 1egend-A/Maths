# -*- coding: utf-8 -*-
"""Journal-grade technical flow diagram (Figure 1 class): the full route from the data to the two surrogates and the QUBO.

Design constraints (deliberately apart from the fs_* poster suite)
--------------------------------------------
* Canvas 183 mm (full double-column width), type 5.6-7.2 pt, rules 0.5-1.0 pt: the printable range of a journal.
* One shape family only (rounded rectangle); hierarchy comes from width, fill and stroke weight, not from piling up shapes;
  there is no real decision branch, so no diamond is drawn.
* Two link styles: solid = data/model flow; dashed = corroboration (the precision arm cross-checking the encodable arm).
* Text says what a box is, never why; every number stays in the caption, so the figure is not overloaded.
* Outputs vector PDF (pdf.fonttype = 42, text selectable and searchable) + 600 dpi PNG + SVG.

Usage:
    python -X utf8 code/60_figures/paper_flow/make_workflow.py
"""
from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.lines import Line2D

# ---------------------------------------------------------------- layout (mm)
W, H = 183.0, 108.0
X_L, X_R = 42.0, 141.0          # centres of the two swimlanes
BW = 70.0                        # swimlane box width
X_T1 = (30.0, 153.0)             # span of the top data box
X_T4 = (33.0, 150.0)             # span of the bottom delivery box

T1 = (86.0, 17.0)
T2 = (59.0, 18.0)
T3 = (31.0, 20.0)
T4 = (6.0, 18.0)

# type sizes (pt, on the 183 mm canvas). Scaled to the 16.3 cm text width the factor is 0.89, so the printed size is FS x 0.89.
# the overflow self-check of section 7 is the only lower bound for these three values: it must be re-run after any increase, and a margin below 1 mm is reported.
FS_T, FS_B, FS_N = 7.8, 6.8, 6.2    # node title / node body / side notes and footnote

# ---------------------------------------------------------------- colours
# the same canon as the other 13 figures (the palette registry). The entries are copied from the registry
# and never re-invented here: this diagram was the one place with a home-made steel palette, and that is now retired.
INK = "#1C1C1C"           # Paper-CVD-4 ink: titles / strokes / structural dots
SUB = "#4E4E4E"           # ink pre-mixed at 0.78: node body (one step lighter than the title, registered as derived)
MUTE = "#7A7F87"          # Paper-CVD-4 gray: links / auxiliary labels
BLUE = "#004571"          # Paper-CVD-4 blue: the single accent (encodable arm / QUBO / delivery frame)
BLUE_FILL = "#E6ECF1"     # blue pre-mixed at 0.10: fill of the primary nodes
GRAY_FILL = "#F4F5F5"     # gray pre-mixed at 0.08: fill of the secondary nodes (near white, told apart by the stroke)
GRAY_EDGE = "#7A7F87"     # Paper-CVD-4 gray: stroke of the secondary nodes
DELIVER_FILL = "#C7D6E0"  # blue pre-mixed at 0.22: fill of the delivery frame

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "pdf.fonttype": 42,      # TrueType, so the text stays selectable and searchable in the PDF
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    # * mathtext must be pinned to Arial: the default fontset falls back to DejaVu, which puts two sans-serif
    #   families in one figure -- the defect a reviewer spots first (measured: ArialMT and DejaVuSans both embedded)
    "mathtext.fontset": "custom",
    "mathtext.rm": "Arial",
    "mathtext.it": "Arial:italic",
    "mathtext.bf": "Arial:bold",
    "mathtext.sf": "Arial",
    "mathtext.default": "it",
    "axes.linewidth": 0.6,
})

fig = plt.figure(figsize=(W / 25.4, H / 25.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.set_aspect("equal")
ax.axis("off")

# figure data: the drawing calls record themselves and the CSV is exported for review (never copy the node table
# afterwards by hand: the hand copy always drifts from what is on the canvas).
NODES, EDGES = [], []


def node(x0, x1, y0, h, title, body, kind):
    """Rounded-rectangle node. kind: data / primary / secondary / deliver"""
    NODES.append(dict(id=len(NODES) + 1, x0=x0, x1=x1, y0=y0, h=h,
                      layer=1 + sum(1 for t in ("T1", "T2", "T3", "T4")
                                    if y0 < globals()[t][0]),
                      title=title))
    style = {
        "data":      (dict(fc="white", ec=INK, lw=0.9), 1.6),
        "primary":   (dict(fc=BLUE_FILL, ec=BLUE, lw=0.9), 1.6),
        "secondary": (dict(fc=GRAY_FILL, ec=GRAY_EDGE, lw=0.9), 1.6),
        "deliver":   (dict(fc=DELIVER_FILL, ec=BLUE, lw=1.2), 1.6),
    }[kind]
    kw, r = style
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, h,
        boxstyle=f"round,pad=0,rounding_size={r}", **kw))

    cx = (x0 + x1) / 2
    ty = y0 + h - 4.6
    ax.text(cx, ty, title, ha="center", va="center",
            fontsize=FS_T, fontweight="bold", color=INK)
    step = 3.9
    y = ty - 4.6
    for line in body:
        ax.text(cx, y, line, ha="center", va="center",
                fontsize=FS_B, color=SUB)
        y -= step


def arrow(p0, p1, dashed=False, head=True, record=True):
    ls = (0, (3.2, 2.0)) if dashed else "-"
    if head:
        ax.annotate("", xy=p1, xytext=p0,
                    arrowprops=dict(arrowstyle="-|>", mutation_scale=7.0,
                                    lw=0.7, color=MUTE, linestyle=ls,
                                    shrinkA=0, shrinkB=0))
    else:
        ax.add_line(Line2D([p0[0], p1[0]], [p0[1], p1[1]],
                           lw=0.7, color=MUTE, linestyle=ls,
                           solid_capstyle="projecting"))
    if record:
        EDGES.append(dict(p0=p0, p1=p1, kind="dashed" if dashed else "solid"))


def elbow(pts):
    """Orthogonal polyline: the first segments carry no arrowhead, the last one does."""
    for a, b in zip(pts[:-2], pts[1:-1]):
        ax.add_line(Line2D([a[0], b[0]], [a[1], b[1]],
                           lw=0.7, color=MUTE, solid_capstyle="projecting"))
    arrow(pts[-2], pts[-1], record=False)
    EDGES.append(dict(p0=pts[0], p1=pts[-1], kind="solid"))


# ---------------------------------------------------------------- nodes
node(X_T1[0], X_T1[1], T1[0], T1[1],
     "Full-factorial composition space",
     ["18,928 cells  =  52 (A) $\\times$ 52 (B) $\\times$ 7 (X)",
      "15,225 labelled  ·  3,703 held out"], "data")

node(X_L - BW / 2, X_L + BW / 2, T2[0], T2[1],
     "Encodable arm",
     ["rank-16 bilinear;  $W$ is 52 $\\times$ 52", "393 coefficients"], "primary")

node(X_R - BW / 2, X_R + BW / 2, T2[0], T2[1],
     "Accuracy arm",
     ["gradient-boosted trees (HGB)", "same 393-column design"], "secondary")

node(X_L - BW / 2, X_L + BW / 2, T3[0], T3[1],
     "QUBO formulation and solve",
     ["$\\min\\, z^{\\mathsf{T}}Qz$ over one-hot blocks",
      "$\\lambda$* = 1.402;  8–11 bit coefficients",
      "exact enumeration · swap-SA · SPQC"], "primary")

node(X_R - BW / 2, X_R + BW / 2, T3[0], T3[1],
     "Out-of-fold validation",
     ["GroupKFold(5) by (A, B) pair",
      "$\\rho$ = 0.889–0.960",
      "conformal 90% / 95%"], "secondary")

# delivery frame: the outputs of both arms sit on one line, each tagged with its producer,
# so that the reader does not take P1 for a product of the left branch (a two-column layout was tried,
# but with a 117 mm frame and 9 mm from the swimlane centre to the frame edge, any column wider than 16 characters overflows)
ax.add_patch(FancyBboxPatch((X_T4[0], T4[0]), X_T4[1] - X_T4[0], T4[1],
                            boxstyle="round,pad=0,rounding_size=1.6",
                            fc=DELIVER_FILL, ec=BLUE, lw=1.2))
NODES.append(dict(id=len(NODES) + 1, x0=X_T4[0], x1=X_T4[1], y0=T4[0], h=T4[1],
                  layer=4, title="Deliverables"))
ax.text((X_T4[0] + X_T4[1]) / 2, T4[0] + 12.1, "Deliverables",
        ha="center", va="center", fontsize=FS_T, fontweight="bold", color=INK)
ax.text((X_T4[0] + X_T4[1]) / 2, T4[0] + 6.0,
        "P1 ranking list (accuracy arm)   ·   P2 / P3 candidate sets (encodable arm)",
        ha="center", va="center", fontsize=FS_B, color=SUB)

# ---------------------------------------------------------------- links
FORK_Y = 82.4
elbow([(91.5, T1[0]), (91.5, FORK_Y), (X_L, FORK_Y), (X_L, T2[0] + T2[1])])
elbow([(91.5, FORK_Y), (X_R, FORK_Y), (X_R, T2[0] + T2[1])])

arrow((X_L, T2[0]), (X_L, T3[0] + T3[1]))
arrow((X_R, T2[0]), (X_R, T3[0] + T3[1]))

arrow((X_L, T3[0]), (X_L, T4[0] + T4[1]))
arrow((X_R, T3[0]), (X_R, T4[0] + T4[1]))

# corroboration: the precision arm produces no candidate; it only re-checks 'the reachable candidates' and 'the final delivery'.
# the dashed link therefore lands on the top edge of the delivery frame (between the two solid arrows) and does not point back at the QUBO:
# pointing back would draw verification as data feeding, which is the wrong direction.
MID_Y = T3[0] + T3[1] / 2
DASH = (0, (3.2, 2.0))
T4_TOP = T4[0] + T4[1]
ax.add_line(Line2D([X_R - BW / 2, 91.5], [MID_Y, MID_Y], lw=0.7, color=MUTE,
                   linestyle=DASH, solid_capstyle="butt"))
ax.add_line(Line2D([91.5, 91.5], [MID_Y, T4_TOP + 2.2], lw=0.7, color=MUTE,
                   linestyle=DASH, solid_capstyle="butt"))
ax.annotate("", xy=(91.5, T4_TOP), xytext=(91.5, T4_TOP + 2.2),
            arrowprops=dict(arrowstyle="-|>", mutation_scale=7.0, lw=0.7,
                            color=MUTE, linestyle=DASH, shrinkA=0, shrinkB=0))
ax.text(93.6, (MID_Y + T4_TOP) / 2, "cross-check",
        ha="center", va="center", rotation=90, fontsize=FS_N,
        color=MUTE, style="italic")
EDGES.append(dict(p0=(X_R - BW / 2, MID_Y), p1=(91.5, T4_TOP), kind="dashed"))

# ---------------------------------------------------------------- footnote (term boundaries, no numbers)
ax.text(W / 2, 1.9,
        "$\\hat{V}_{Q}$ and $\\hat{V}_{P1}$ rank within one anion family only; "
        "neither is a calibrated estimate of $V$.",
        ha="center", va="bottom", fontsize=FS_N, color=MUTE, style="italic")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
out = os.path.join(ROOT, "outputs", "figures", "paper_flow")
fdir = os.path.join(ROOT, "data", "processed", "figdata")
os.makedirs(out, exist_ok=True)


# ---------------------------------------------------------------- overflow self-check
# at the 16.3 cm text width, 6.2 pt inside the figure prints at about 5.4 pt, and the eye cannot see a 0.5 mm overflow.
# criterion: measure the bounding box of every text, compare it with the four sides of its box, and report a margin below 1 mm (blocked before rendering, not judged from the picture).
def check_overflow(pad_mm=1.0):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    boxes = [(p.get_x(), p.get_y(), p.get_width(), p.get_height())
             for p in ax.patches if p.get_width() > 5]
    bad = []
    for t in ax.texts:
        if not t.get_text().strip():
            continue
        bb = t.get_window_extent(renderer=r)
        x0t, y0t = inv.transform((bb.x0, bb.y0))
        x1t, y1t = inv.transform((bb.x1, bb.y1))
        cx, cy = t.get_position()
        host = next((b for b in boxes
                     if b[0] <= cx <= b[0] + b[2] and b[1] <= cy <= b[1] + b[3]), None)
        if host is None:
            continue
        x0, y0, w, h = host
        margin = min(x0t - x0, (x0 + w) - x1t, y0t - y0, (y0 + h) - y1t)
        if margin < pad_mm:
            bad.append((round(margin, 2), t.get_text()[:46]))
    for m, s in sorted(bad):
        print(f"  [overflow] margin={m:+.2f} mm  {s}")
    print(f"  overflow: {len(bad)} text(s) with margin < {pad_mm} mm "
          f"(of {sum(1 for t in ax.texts if t.get_text().strip())} labels)")
    return bad


check_overflow()


# ---------------------------------------------------------------- export the figure data (for review)
def export_data():
    """Write the nodes, edges, texts and layout parameters to CSV.

    The edge table is recorded by arrow()/elbow() while drawing and its ends are snapped back to the nodes;
    a second topology table copied by hand would let the figure and the registry drift apart unnoticed.
    """
    import csv as _csv
    os.makedirs(fdir, exist_ok=True)

    def host(x, y, tol=2.0):
        for n in NODES:
            if (n["x0"] - tol <= x <= n["x1"] + tol
                    and n["y0"] - tol <= y <= n["y0"] + n["h"] + tol):
                return n["id"]
        return None

    def host_dir(x, y, up):
        """Draw the fork in the gap between the two layers, taking the nearer layer in the direction of travel."""
        cand = [n for n in NODES if n["x0"] - 2 <= x <= n["x1"] + 2] or NODES
        pool = ([n for n in cand if n["y0"] >= y] if up
                else [n for n in cand if n["y0"] + n["h"] <= y])
        if not pool:
            return None
        return (min(pool, key=lambda n: n["y0"]) if up
                else max(pool, key=lambda n: n["y0"] + n["h"]))["id"]

    rows = []
    for i, e in enumerate(EDGES, 1):
        s = host(*e["p0"]) or host_dir(e["p0"][0], e["p0"][1], up=True)
        d = host(*e["p1"]) or host_dir(e["p1"][0], e["p1"][1], up=False)
        rows.append(dict(id=i, src=s, dst=d, kind=e["kind"],
                         x0=e["p0"][0], y0=e["p0"][1], x1=e["p1"][0], y1=e["p1"][1]))

    with open(os.path.join(fdir, "wf_nodes.csv"), "w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f)
        w.writerow(["id", "layer", "x0", "x1", "y0", "h", "title"])
        for n in NODES:
            w.writerow([n["id"], n["layer"], f'{n["x0"]:.6g}', f'{n["x1"]:.6g}',
                        f'{n["y0"]:.6g}', f'{n["h"]:.6g}', n["title"]])

    with open(os.path.join(fdir, "wf_edges.csv"), "w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f)
        w.writerow(["id", "src", "dst", "kind", "x0", "y0", "x1", "y1"])
        for r in rows:
            w.writerow([r["id"], r["src"], r["dst"], r["kind"],
                        f'{r["x0"]:.6g}', f'{r["y0"]:.6g}',
                        f'{r["x1"]:.6g}', f'{r["y1"]:.6g}'])

    labels = [t.get_text().replace("\n", " ") for t in ax.texts if t.get_text().strip()]
    with open(os.path.join(fdir, "wf_text.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(labels) + "\n")

    meta = [("canvas_w_mm", W), ("canvas_h_mm", H),
            ("fs_title", FS_T), ("fs_body", FS_B), ("fs_note", FS_N),
            ("n_nodes", len(NODES)), ("n_edges", len(rows)),
            ("n_dashed", sum(1 for r in rows if r["kind"] == "dashed")),
            ("n_labels", len(labels)),
            ("n_unresolved", sum(1 for r in rows if r["src"] is None or r["dst"] is None))]
    with open(os.path.join(fdir, "wf_meta.csv"), "w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f)
        w.writerow(["key", "value"])
        w.writerows(meta)

    print(f"  data: {len(NODES)} nodes / {len(rows)} edges / {len(labels)} labels -> {fdir}")
    for r in rows:
        print(f"    edge {r['id']}: {r['src']} -> {r['dst']}  {r['kind']}")
    return rows


export_data()

for ext, kw in (("pdf", {}), ("png", {"dpi": 600}), ("svg", {})):
    p = os.path.join(out, f"workflow.{ext}")
    fig.savefig(p, **kw)
    print("WROTE", p, os.path.getsize(p), "B")
plt.close(fig)
