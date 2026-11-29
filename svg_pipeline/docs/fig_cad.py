"""Figure 1: Fusion 360 render of 's90 345' (preview image embedded in the .f3z)
with the parts labelled and a schematic laser + beam path drawn on top."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
img = Image.open(os.path.join(HERE, "cad", "assembly_preview.png")).convert("RGBA")
bg = Image.new("RGBA", img.size, "white"); bg.alpha_composite(img); img = np.asarray(bg.convert("RGB"))

INK, SUB, BEAM = "#1f1f1f", "#5c5c5c", "#d0021b"
fig, ax = plt.subplots(figsize=(7.4, 5.0), dpi=200)
ax.imshow(img)
ax.set_ylim(935, 165); ax.axis("off")

mirror_c = np.array([594.0, 345.0])
tail = np.array([318.0, 632.0])
u = (mirror_c - tail) / np.linalg.norm(mirror_c - tail)
nose = tail + 115 * u
# schematic laser pointer body (not modelled in CAD)
ax.plot(*zip(tail, nose), color="#3a3a3a", lw=11, solid_capstyle="round", alpha=0.9, zorder=3)
ax.plot(*zip(tail, nose), color="#9a9a9a", lw=7, solid_capstyle="round", zorder=4)
ax.plot(*zip(nose - 6 * u, nose), color=BEAM, lw=7, solid_capstyle="butt", zorder=5)
# incident and reflected beam
ax.plot(*zip(nose, mirror_c), color=BEAM, lw=1.8, zorder=6)
ax.scatter(*mirror_c, s=28, color=BEAM, zorder=7, edgecolors="white", linewidths=0.8)
out_end = np.array([150.0, 215.0])
ax.add_patch(FancyArrowPatch(mirror_c, out_end, arrowstyle="-|>", mutation_scale=12,
                             color=BEAM, lw=1.8, ls=(0, (5, 3)), zorder=6))
ax.text(out_end[0] - 4, out_end[1] - 14, "reflected beam\nto wall (distance D)", color=BEAM,
        fontsize=8, ha="left", va="bottom", fontweight="bold")

labels = []  # (title, sub, target, (x, y), side)
def label(text, xy, xytext, sub=None, side="right"):
    labels.append((text, sub, np.array(xy, float), xytext, side))

label("Mirror, 1 in. square", (565, 290), (1015, 250), "tilts up/down (tilt angle \u03b8)")
label("Tilt servo (S90)", (700, 600), (1015, 520), "tilts the mirror; beam moves 2\u03b8")
label("Base frame", (885, 590), (1015, 700))
label("Laser pointer", tail + 0.55 * (nose - tail), (-215, 400), "schematic only,\nnot in the CAD", "left")
label("Pan servo (S90)", (240, 650), (-215, 600), "turns the laser\nside to side (\u03c6)", "left")
label("Spur gear", (300, 805), (-215, 830), None, "left")

ax.set_xlim(-225, 1200)
fig.canvas.draw()
r = fig.canvas.get_renderer()
inv = ax.transData.inverted()
for title, sub, target, (x, y), side in labels:
    t = ax.text(x, y, title, fontsize=8.5, color=INK, fontweight="bold", ha="left", va="top", zorder=8)
    items = [t]
    if sub:
        items.append(ax.text(x, y + 30, sub, fontsize=7, color=SUB, ha="left", va="top",
                             linespacing=1.15, zorder=8))
    fig.canvas.draw()
    x1 = max(inv.transform(i.get_window_extent(r))[1][0] for i in items)
    ty = y + 9  # vertical middle of the title line
    start = np.array([x1 + 8, ty]) if side == "left" else np.array([x - 8, ty])
    ax.plot(*zip(start, target), color=INK, lw=0.8, zorder=8)
    ax.scatter(*target, s=10, color=INK, zorder=9)
fig.tight_layout(pad=0.2)
fig.savefig(os.path.join(HERE, "figures", "fig1_cad_annotated.png"), facecolor="white",
            bbox_inches="tight", pad_inches=0.05)
