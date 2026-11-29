"""Builds every figure used in WRITEUP.pdf.   python docs/make_figures.py"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import svg_to_path as s2p  # noqa: E402

FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)
INK, SUB, GRID = "#1f1f1f", "#5c5c5c", "#e4e4e4"
BLUE, ORANGE, BEAM = "#257de0", "#f47230", "#d0021b"
plt.rcParams.update({"font.size": 8, "axes.edgecolor": "#9a9a9a", "axes.labelcolor": INK,
                     "xtick.color": SUB, "ytick.color": SUB, "axes.spines.top": False,
                     "axes.spines.right": False})

PATHS = {c: s2p.svg_to_laser_path(os.path.join(ROOT, "svg", c + ".svg")) for c in "MXET"}

# Same placeholder IK as the firmware
PAN_LIMIT, TILT_LIMIT = 25.0, 20.0
def ik(x, y, D):
    two_t = math.atan2(y, D)
    phi = math.atan2(x * math.cos(two_t), D)
    return math.degrees(phi), math.degrees(two_t) / 2

def scan(path, H, D):
    mp = mt = 0.0
    for x, y, _ in path.scaled(H):
        p, t = ik(x, y, D)
        mp, mt = max(mp, abs(p)), max(mt, abs(t))
    return mp, mt

def fits(path, H, D):
    mp, mt = scan(path, H, D)
    return mp <= PAN_LIMIT and mt <= TILT_LIMIT

def largest_height(path, D):
    lo, hi = 0.0, 50.0
    while fits(path, hi, D):
        hi *= 2
    while hi - lo > 0.5:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fits(path, mid, D) else (lo, mid)
    return lo


# ---------------------------------------------------------------- fig 2 pipeline
def fig_pipeline():
    fig, ax = plt.subplots(figsize=(7.2, 2.3), dpi=200)
    ax.set_xlim(0, 100); ax.set_ylim(0, 30); ax.axis("off")
    boxes = [
        (1, "SVG files", "svg/M.svg ... T.svg\nsingle-line strokes", "#f3f3f3"),
        (21, "svg_to_path.py", "parse > resample\n> order > normalize", "#e8f1fc"),
        (41, "Generated headers", "laser_paths.h\nPROGMEM, normalized", "#f3f3f3"),
        (61, "Nano firmware", "scale by H, IK(D)\n> servo angles", "#e8f1fc"),
        (81, "Servos + laser", "pan laser, tilt mirror\n> long exposure", "#fdeeee"),
    ]
    w, h, y = 18, 15, 9
    for x, title, sub, fc in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                    fc=fc, ec="#b5b5b5", lw=0.8))
        ax.text(x + w / 2, y + h - 3.6, title, ha="center", va="center", fontsize=8.2,
                fontweight="bold", color=INK)
        ax.text(x + w / 2, y + 5.2, sub, ha="center", va="center", fontsize=6.6, color=SUB,
                linespacing=1.3)
    for x, _, _, _ in boxes[:-1]:
        ax.add_patch(FancyArrowPatch((x + w + 0.4, y + h / 2), (x + 20 - 0.4, y + h / 2),
                                     arrowstyle="-|>", mutation_scale=9, color=INK, lw=0.9))
    ax.annotate("", xy=(21, 5.5), xytext=(59.5, 5.5),
                arrowprops=dict(arrowstyle="-", color="#9a9a9a", lw=0.6, ls=(0, (2, 2))))
    ax.text(40, 3.3, "this deliverable: distance-independent geometry", ha="center",
            fontsize=6.8, color=SUB, style="italic")
    ax.annotate("", xy=(61, 5.5), xytext=(99, 5.5),
                arrowprops=dict(arrowstyle="-", color="#9a9a9a", lw=0.6, ls=(0, (2, 2))))
    ax.text(80, 3.3, "next: kinematics (D, offsets, Newton-Raphson)", ha="center",
            fontsize=6.8, color=SUB, style="italic")
    fig.savefig(os.path.join(FIG, "fig2_pipeline.png"), bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ---------------------------------------------------------------- fig 3 geometry
def _arc(ax, c, r, a0, a1, label, lpos, color=INK):
    a = np.radians(np.linspace(a0, a1, 40))
    ax.plot(c[0] + r * np.cos(a), c[1] + r * np.sin(a), color=color, lw=0.8)
    ax.text(*lpos, label, fontsize=8, color=color, ha="center", va="center")


def fig_geometry():
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), dpi=200)
    D, L = 10.0, 2.2
    # ---- side view: mirror tilt theta, beam elevation 2 theta
    ax = axes[0]
    th = math.radians(11)
    ax.axhline(0, color="#d5d5d5", lw=0.6, zorder=0)
    m = 0.9  # mirror half length, drawn tilted by theta from vertical
    ax.plot([m * math.sin(th), -m * math.sin(th)], [-m * math.cos(th), m * math.cos(th)],
            color=INK, lw=3, solid_capstyle="butt")
    ax.plot([0, 1.25 * math.cos(th)], [0, 1.25 * math.sin(th)], color=SUB, lw=0.7, ls=(0, (3, 2)))
    ax.plot([0, 0], [0, 1.0], color=SUB, lw=0.6, ls=(0, (2, 2)))
    L = 3.4
    ax.plot([L, 0], [0, 0], color=BEAM, lw=1.4)                          # incoming
    ax.add_patch(FancyBboxPatch((L, -0.18), 1.4, 0.36, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc="#bdbdbd", ec=INK, lw=0.6))
    ax.text(L + 0.7, -0.3, "laser", fontsize=7, ha="center", va="top", color=INK)
    y_hit = D * math.tan(2 * th)
    ax.annotate("", xy=(D, y_hit), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color=BEAM, lw=1.4, mutation_scale=9))
    ax.plot([D, D], [-1.2, y_hit + 1.0], color="#9a9a9a", lw=2)
    ax.text(D + 0.15, y_hit + 0.85, "wall", fontsize=7, color=SUB, ha="left")
    _arc(ax, (0, 0), 1.5, 0, math.degrees(2 * th), "", (0, 0))
    ax.text(1.95 * math.cos(th), 1.95 * math.sin(th), "2\u03b8", fontsize=8, color=INK,
            va="center", ha="left")
    _arc(ax, (0, 0), 0.75, 90, 90 + math.degrees(th), "", (0, 0))
    ax.text(-0.42, 1.05, "\u03b8", fontsize=8, color=INK)
    ax.annotate("", xy=(D, -0.85), xytext=(0, -0.85),
                arrowprops=dict(arrowstyle="<->", color=SUB, lw=0.6))
    ax.text(D / 2 + 1.2, -1.05, "D", fontsize=8, color=INK, ha="center", va="top")
    ax.annotate("", xy=(D - 0.35, y_hit), xytext=(D - 0.35, 0),
                arrowprops=dict(arrowstyle="<->", color=SUB, lw=0.6))
    ax.text(D - 0.5, y_hit / 2, "y", fontsize=8, color=INK, ha="right", va="center")
    ax.set_title("Side view: tilting the mirror by \u03b8 moves the beam 2\u03b8\n"
                 "y = D tan(2\u03b8)", fontsize=7.5)
    ax.set_xlim(-1.2, D + 1.4); ax.set_ylim(-1.6, y_hit + 1.4); ax.set_aspect("equal"); ax.axis("off")
    # ---- top view: laser pan phi
    ax = axes[1]
    ph = math.radians(14)
    L = 4.2
    ax.axhline(0, color="#d5d5d5", lw=0.6, zorder=0)
    ax.plot([0, 0], [-1.3, 1.3], color=INK, lw=3, solid_capstyle="butt")
    ax.text(-0.15, 1.35, "mirror (1 in.)", fontsize=6.5, color=INK, ha="center", va="bottom")
    piv = np.array([L + 0.4, 0.0])
    hit = np.array([0.0, -piv[0] * math.tan(ph)])
    ax.plot(*zip(piv, hit), color=BEAM, lw=1.4)
    ax.add_patch(FancyBboxPatch((piv[0] - 0.15, -0.18), 1.4, 0.36,
                                boxstyle="round,pad=0.02,rounding_size=0.1", fc="#bdbdbd", ec=INK,
                                lw=0.6, transform=matplotlib.transforms.Affine2D().rotate_around(
                                    piv[0], 0, ph) + ax.transData))
    ax.plot(*piv, "o", color=INK, ms=3)
    ax.text(piv[0] - 0.25, 0.3, "pan pivot", fontsize=6.5, color=SUB, ha="right", va="bottom")
    end = hit + np.array([D, D * math.tan(ph)])
    ax.annotate("", xy=end, xytext=hit, arrowprops=dict(arrowstyle="-|>", color=BEAM, lw=1.4,
                                                       mutation_scale=9))
    ax.plot([D, D], [-1.6, end[1] + 0.9], color="#9a9a9a", lw=2)
    _arc(ax, piv, 1.15, 180, 180 + math.degrees(ph), "", (0, 0))
    a = math.pi + ph / 2
    ax.text(piv[0] + 1.45 * math.cos(a), 1.45 * math.sin(a), "\u03c6", fontsize=8, color=INK,
            ha="center", va="center")
    _arc(ax, hit, 2.0, 0, math.degrees(ph), "", (0, 0))
    ax.text(hit[0] + 2.35 * math.cos(ph / 2), hit[1] + 2.35 * math.sin(ph / 2), "\u03c6",
            fontsize=8, color=INK, ha="center", va="center")
    ax.plot([0, 2.6], [hit[1], hit[1]], color=SUB, lw=0.6, ls=(0, (2, 2)))
    ax.annotate("", xy=(-0.25, hit[1]), xytext=(-0.25, 0), arrowprops=dict(arrowstyle="<->",
                                                                          color=SUB, lw=0.6))
    ax.text(-0.35, hit[1] / 2, "L tan\u03c6", fontsize=6.5, color=INK, ha="right", va="center")
    ax.text(D - 0.45, end[1] / 2, "x", fontsize=8, color=INK, ha="right", va="center")
    ax.annotate("", xy=(D - 0.25, end[1]), xytext=(D - 0.25, 0),
                arrowprops=dict(arrowstyle="<->", color=SUB, lw=0.6))
    ax.set_title("Top view: panning the laser by \u03c6 (spot slides L tan\u03c6 on the mirror)\n"
                 "x = D tan(\u03c6) / cos(2\u03b8)   (ideal model)", fontsize=7.5)
    ax.set_xlim(-2.0, D + 0.8); ax.set_ylim(-3.4, 3.65); ax.set_aspect("equal"); ax.axis("off")
    fig.tight_layout(w_pad=1.5)
    fig.savefig(os.path.join(FIG, "fig3_geometry.png"), bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ---------------------------------------------------------------- fig 4 letters
def fig_letters():
    fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.35), dpi=200)
    for ax, c in zip(axes, "MXET"):
        s2p.plot_preview(PATHS[c], None, ax=ax)
        ax.tick_params(labelsize=6)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color="#c8102e", lw=2.5, label="beam on"),
               Line2D([], [], color="#7a7a7a", lw=1, ls=(0, (3, 2)), label="beam off (travel)"),
               Line2D([], [], marker="o", color="#2e8b57", lw=0, label="stroke start (number = order)"),
               Line2D([], [], marker="o", mfc="none", mec="#1f5fbf", lw=0, label="corner / stroke end")]
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=6.6, frameon=False,
               bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(os.path.join(FIG, "fig4_letters.png"), bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ---------------------------------------------------------------- fig 5 resampling
def fig_resampling():
    seg = s2p.CubicBezier((0, 0), (0.05, 1.6), (0.55, -0.9), (1, 0.6))
    N = 24
    t_uniform = np.linspace(0, 1, N + 1)
    stats = s2p.SolverStats()
    L = s2p.arc_length(seg, 1.0, n=64)
    t_arc = [0.0] + [s2p.t_at_length(seg, L * i / N, L, stats) for i in range(1, N)] + [1.0]

    def chords(ts):
        p = np.array([seg.point(t) for t in ts])
        s = np.array([s2p.arc_length(seg, t, n=64) for t in ts])
        return p, np.diff(s)  # arc length between consecutive samples

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.35), dpi=200,
                             gridspec_kw={"width_ratios": [1, 1, 0.9]})
    dense = np.array([seg.point(t) for t in np.linspace(0, 1, 300)])
    for ax, ts, title in [(axes[0], t_uniform, "Equal steps in t"),
                          (axes[1], t_arc, "Equal arc length (Newton)")]:
        p, c = chords(ts)
        ax.plot(dense[:, 0], dense[:, 1], color="#cfcfcf", lw=3, solid_capstyle="round")
        ax.scatter(p[:, 0], p[:, 1], s=9, color=BLUE, zorder=3)
        ax.set_title("%s\nspacing (max-min)/mean: %.1f%%" % (title, 100 * (c.max() - c.min()) / c.mean()),
                     fontsize=7.5)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)
    # convergence history for one representative solve
    target = 0.37 * L
    t, lo, hi, hist = target / L, 0.0, 1.0, []
    for _ in range(8):
        g = s2p.arc_length(seg, t) - target
        hist.append(max(abs(g) / L, 1e-17))
        if abs(g) / L < 1e-9:  # same tolerance as svg_to_path.t_at_length
            break
        if g > 0: hi = t
        else: lo = t
        t_new = t - g / seg.speed(t)
        t = t_new if lo < t_new < hi else (lo + hi) / 2
    ax = axes[2]
    ax.semilogy(range(len(hist)), hist, color=BLUE, lw=2, marker="o", ms=4)
    ax.set_xlabel("Newton iteration"); ax.set_ylabel("|s(t) - target| / L")
    ax.set_title("Convergence of one solve", fontsize=7.5)
    ax.axhline(1e-9, color=SUB, lw=0.7, ls=(0, (3, 2)))
    ax.text(len(hist) - 1, 2e-9, "tolerance", fontsize=6.5, color=SUB, ha="right", va="bottom")
    ax.set_xticks(range(len(hist)))
    ax.grid(True, color=GRID, lw=0.5); ax.set_ylim(1e-15, 1)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig5_resampling.png"), bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
    return stats.as_dict()


# ---------------------------------------------------------------- fig 6 distance
def fig_distance():
    Ds = np.linspace(300, 3000, 46)
    H = 200.0
    pans = [scan(PATHS["M"], H, D)[0] for D in Ds]
    tilts = [scan(PATHS["M"], H, D)[1] for D in Ds]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.5), dpi=200)
    ax = axes[0]
    ax.plot(Ds / 304.8, pans, color=BLUE, lw=2, label="max |pan|  φ")
    ax.plot(Ds / 304.8, tilts, color=ORANGE, lw=2, label="max |mirror tilt|  θ")
    ax.set_xlabel("projection distance D (ft)"); ax.set_ylabel("angle (deg)")
    ax.set_title("Angles needed for a 200 mm tall M", fontsize=7.5)
    ax.legend(fontsize=6.5, frameon=False); ax.grid(True, color=GRID, lw=0.5)
    ax = axes[1]
    hs = [min(largest_height(PATHS[c], D) for c in "MXET") for D in Ds]
    ax.plot(Ds / 304.8, np.array(hs) / 25.4, color=BLUE, lw=2)
    for d_ft in (2, 5, 8):
        D = d_ft * 304.8
        h = min(largest_height(PATHS[c], D) for c in "MXET")
        ax.scatter([d_ft], [h / 25.4], s=14, color=BLUE, zorder=3)
        ax.annotate("%d ft: %.0f in" % (d_ft, h / 25.4), (d_ft, h / 25.4), xytext=(6, -10),
                    textcoords="offset points", fontsize=6.5, color=INK)
    ax.set_xlabel("projection distance D (ft)"); ax.set_ylabel("largest letter height (in)")
    ax.set_title("Largest height all four letters fit\n(pan ≤ 25°, tilt ≤ 20°, bisection)", fontsize=7.5)
    ax.grid(True, color=GRID, lw=0.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig6_distance.png"), bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


if __name__ == "__main__":
    fig_pipeline(); fig_geometry(); fig_letters(); r = fig_resampling(); fig_distance()
    print("resampling solver stats:", r)
    for D in (610, 1524, 2438):
        print("D=%d largest common height %.0f mm" % (D, min(largest_height(PATHS[c], D) for c in "MXET")))
    print("M at D=610 H=200:", scan(PATHS["M"], 200, 610))
