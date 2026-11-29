"""Builds docs/WRITEUP.pdf.   python docs/make_figures.py && python docs/build_writeup.py"""
import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, PageBreak,
                                Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import svg_to_path as s2p  # noqa: E402

FONT_DIR = "/usr/share/fonts/truetype"
for name, f in [("Sans", "liberation/LiberationSans-Regular.ttf"),
                ("Sans-Bold", "liberation/LiberationSans-Bold.ttf"),
                ("Sans-Italic", "liberation/LiberationSans-Italic.ttf"),
                ("Sans-BoldItalic", "liberation/LiberationSans-BoldItalic.ttf"),
                ("Mono", "dejavu/DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, f)))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Italic",
                              boldItalic="Sans-BoldItalic")

INK = colors.HexColor("#1f1f1f")
SUB = colors.HexColor("#5c5c5c")
RULE = colors.HexColor("#d5d5d5")
ACCENT = colors.HexColor("#1b64be")
TINT = colors.HexColor("#f4f6f9")

body = ParagraphStyle("body", fontName="Sans", fontSize=10.5, leading=14.2, textColor=INK,
                      spaceAfter=6)
small = ParagraphStyle("small", parent=body, fontSize=9, leading=12, textColor=SUB)
caption = ParagraphStyle("caption", parent=body, fontSize=8.8, leading=11.5, textColor=SUB,
                         spaceBefore=3, spaceAfter=10)
h1 = ParagraphStyle("h1", parent=body, fontName="Sans-Bold", fontSize=14, leading=18,
                    spaceBefore=14, spaceAfter=6, textColor=INK, keepWithNext=1)
h2 = ParagraphStyle("h2", parent=body, fontName="Sans-Bold", fontSize=11.5, leading=15,
                    spaceBefore=9, spaceAfter=4, textColor=INK, keepWithNext=1)
title = ParagraphStyle("title", parent=body, fontName="Sans-Bold", fontSize=20, leading=25,
                       spaceAfter=4)
subtitle = ParagraphStyle("subtitle", parent=body, fontSize=11, leading=15, textColor=SUB,
                          spaceAfter=14)
eq = ParagraphStyle("eq", parent=body, alignment=TA_CENTER, fontSize=10.5, leading=15,
                    spaceBefore=2, spaceAfter=8)
cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=11.5, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Sans-Bold")
code = ParagraphStyle("code", fontName="Mono", fontSize=8.2, leading=10.8, textColor=INK,
                      backColor=TINT, borderPadding=(6, 6, 6, 6), spaceBefore=4, spaceAfter=10,
                      leftIndent=6, rightIndent=6)

W = letter[0] - 2 * 0.9 * inch


def P(t, s=body):
    return Paragraph(t, s)


def fig(name, width, cap, num):
    path = os.path.join(HERE, "figures", name)
    from PIL import Image as PImage
    w, h = PImage.open(path).size
    img = Image(path, width=width, height=width * h / w)
    return KeepTogether([img, P("<b>Figure %d.</b> %s" % (num, cap), caption)])


def table(rows, widths, header=True):
    data = [[P(str(c), cellb if (header and i == 0) else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, hAlign="LEFT")
    st = [("LINEBELOW", (0, 0), (-1, 0), 0.8, INK) if header else ("NOSPLIT", (0, 0), (-1, -1)),
          ("LINEBELOW", (0, -1), (-1, -1), 0.5, RULE),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    for i in range(1, len(rows) - 1):
        st.append(("LINEBELOW", (0, i), (-1, i), 0.3, RULE))
    t.setStyle(TableStyle(st))
    return KeepTogether(t)


def bullets(items, style=body):
    return ListFlowable([ListItem(P(i, style), leftIndent=12, value="•") for i in items],
                        bulletType="bullet", start="•", leftIndent=12, bulletFontName="Sans",
                        bulletFontSize=9, spaceAfter=6)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Sans", 8)
    canvas.setFillColor(SUB)
    canvas.drawString(0.9 * inch, 0.55 * inch, "MXET 345 Laser Projector  |  Deliverable 1: SVG to laser path")
    canvas.drawRightString(letter[0] - 0.9 * inch, 0.55 * inch, "%d" % doc.page)
    canvas.restoreState()


# ------------------------------------------------------------------ numbers
paths = {c: s2p.svg_to_laser_path(os.path.join(ROOT, "svg", c + ".svg")) for c in "MXET"}
draw_s = {"M": 4.1, "X": 3.4, "E": 4.0, "T": 2.6}   # from tests/host/check_sim.py
letter_rows = [["Letter", "Strokes", "Points", "Corners", "Drawn length", "Beam-off travel",
                "Flash (bytes)", "Draw time*"]]
tot_pts = 0
for c, p in paths.items():
    d, t = p.lengths()
    corners = sum(1 for q in p.points if q.flags & s2p.CORNER)
    tot_pts += len(p.points)
    letter_rows.append([c, p.n_strokes, len(p.points), corners, "%.2f" % d, "%.2f" % t,
                        5 * len(p.points), "%.1f s" % draw_s[c]])

story = []
story += [P("Laser Projector: SVG to Laser Path", title),
          P("MXET 345 final project, deliverable 1: letter SVGs, path converter, Nano output, "
            "and the hand-off to the kinematics code. November 28, 2026.", subtitle)]

# ------------------------------------------------------------------ 1 summary
story += [P("1. Summary", h1),
          P("The goal is four long-exposure photos showing the letters M, X, E and T drawn by the "
            "laser on a wall. This first deliverable covers everything up to the motors. It "
            "provides one single-line SVG per letter, plus a Python converter "
            "(<font face='Mono'>svg_to_path.py</font>) that turns any such SVG into an ordered "
            "list of points the laser must visit. The converter also writes that list as an "
            "Arduino header the Nano stores in flash."),
          P("The key design decision is that the converted path is <b>distance independent</b>. "
            "Every point is stored in normalized units, with the drawing centered on (0, 0) and "
            "its larger dimension spanning −1 to +1. The projection distance D and the letter "
            "height H are applied at run time on the Nano, so the same files draw correctly whether "
            "the wall is 2 ft or 10 ft away. A demo sketch shows this end to end. Its placeholder "
            "inverse kinematics marks exactly where the team's forward kinematics and "
            "Newton-Raphson solver will plug in."),
          bullets([
              "<b>svg/</b>: <font face='Mono'>M.svg, X.svg, E.svg, T.svg</font>, single-line strokes on a 100 × 140 grid.",
              "<b>svg_to_path.py</b>: converter, usable as a command-line tool or imported as a module (standard library only).",
              "<b>generated/</b>: <font face='Mono'>laser_paths.h</font> plus one <font face='Mono'>path_X.h</font> per letter (PROGMEM), CSVs and previews.",
              "<b>arduino/laser_letters_demo/</b>: stand-alone PlatformIO sketch that draws the letters at any D and H.",
              "<b>tests/</b>: 17 unit tests, plus a host simulation that runs the real firmware and checks where every dot lands.",
          ])]

# ------------------------------------------------------------------ 2 hardware
story += [P("2. Hardware and coordinate frames", h1),
          P("Figure 1 is the team's Fusion 360 model (<font face='Mono'>s90 345.f3z</font>). The "
            "image is the design's own rendered preview, extracted from the archive. The pan servo "
            "(left, mounted upside down over a spur gear) turns the laser pointer side to side. The "
            "tilt servo (right) tilts the 1-inch square mirror up and down. The laser pointer is "
            "not modeled in the CAD yet, so it and the beam are drawn schematically."),
          fig("fig1_cad_annotated.png", W * 0.92,
              "Fusion 360 render of <i>s90 345</i> with parts labeled. The laser body and beam "
              "path (red) are schematic overlays, since the laser is not in the CAD. Beam "
              "directions are illustrative only.", 1),
          P("<b>Conventions used everywhere in the code.</b> Facing the wall: +x is right, +y is "
            "up, and z points from the mirror to the wall, which lies at z = D. The origin of "
            "the wall frame is where the beam lands with both servos at their neutral "
            "angle, so a drawing centered on (0, 0) is centered on the neutral spot. SVG files "
            "use a y-down convention, and the converter flips it."),
          fig("fig3_geometry.png", W,
              "Ideal geometry used by the placeholder inverse kinematics. Left: a mirror tilt of "
              "θ turns the reflected beam by 2θ. Right: the laser's pan angle φ "
              "carries through the mirror unchanged, because the mirror's tilt axis is horizontal. "
              "Panning also slides the spot across the mirror by L·tanφ. In the top view, "
              "the reflected beam passes above the laser.", 2)]

# ------------------------------------------------------------------ 3 pipeline
story += [KeepTogether([P("3. Pipeline", h1),
          fig("fig2_pipeline.png", W,
              "Where this deliverable sits. Everything left of the Nano is geometry only. "
              "Distance, size and mechanism details are applied on the Nano.", 3)]),
          P("Keeping the converter free of distance and mechanism details means the kinematics "
            "work can change (new offsets, a new solver, recalibrated servo zeros) without "
            "regenerating a single file. It also means one header serves every projection "
            "distance. The converter is also importable, so the existing streaming script "
            "(<font face='Mono'>src/svg.py</font>) could call <font face='Mono'>svg_to_laser_path()</font> "
            "if the team later prefers to send points over USB instead of storing them in flash.")]

# ------------------------------------------------------------------ 4 letters
story += [P("4. Letter design", h1),
          P("A laser draws lines, not filled shapes, so each letter is a <b>centerline</b> drawing, "
            "not a font outline (an outline would be traced as a double line). The stroke "
            "order was chosen for long-exposure photography:"),
          bullets([
              "<b>M</b>: one continuous stroke (left leg up, down to the middle vertex, up, down the right leg), so the beam never switches off.",
              "<b>X</b>: two diagonals with one beam-off jump. The converter reverses the second diagonal so the jump runs along the bottom edge.",
              "<b>E</b>: a C-shape (top bar, spine, bottom bar), then the middle bar. A single stroke would have to retrace part of the spine with the beam on. That segment would get twice the exposure and look brighter in the photo.",
              "<b>T</b>: the top bar, then the stem. The beam-off move back to the bar's center runs along the bar, so a slow laser turn-off cannot leave a stray mark.",
          ]),
          fig("fig4_letters.png", W,
              "Converter output for the four letters, in normalized units. Red: beam on. Dashed: "
              "beam-off travel. Green: stroke starts in drawing order. Blue rings: corners and "
              "stroke ends, where the firmware dwells.", 4),
          table(letter_rows, [0.55 * inch, 0.6 * inch, 0.55 * inch, 0.62 * inch, 0.85 * inch,
                              0.95 * inch, 0.8 * inch, 0.78 * inch]),
          P("Lengths are in normalized units, where the letter height is 2.0. *Draw time with "
            "the demo's defaults (25 ms per point, 80 ms per corner, 400 ms settle after a "
            "beam-off jump), measured in the host simulation. All four tables total "
            "%d points, or %d bytes of the Nano's 30 KB flash." % (tot_pts, 5 * tot_pts), small)]

# ------------------------------------------------------------------ 5 algorithm
story += [P("5. How the converter works", h1),
          P("5.1 Parsing", h2),
          P("The converter reads <font face='Mono'>&lt;path&gt;</font>, <font face='Mono'>&lt;line&gt;</font>, "
            "<font face='Mono'>&lt;polyline&gt;</font>, <font face='Mono'>&lt;polygon&gt;</font>, "
            "<font face='Mono'>&lt;rect&gt;</font>, <font face='Mono'>&lt;circle&gt;</font> and "
            "<font face='Mono'>&lt;ellipse&gt;</font>. It handles every path command (M L H V C S Q T A Z, "
            "absolute and relative, including implicit repeats and compact arc flags). Each "
            "<font face='Mono'>transform</font> on an element and its parent groups is composed into one "
            "affine matrix, so files exported from Inkscape or Illustrator work as-is. Hidden "
            "elements and <font face='Mono'>&lt;defs&gt;</font> are skipped. Each subpath becomes one "
            "<i>stroke</i>: a connected run drawn with the beam on."),
          P("5.2 Even point spacing: Simpson's rule and Newton-Raphson", h2),
          P("In a long exposure, brightness depends on how long the beam spends per millimeter. The "
            "firmware spends a constant time per point, so the points must be evenly spaced <i>along "
            "the curve</i>. For straight lines this is trivial. For Bezier curves and arcs, equal steps "
            "in the curve parameter t bunch points together where the curve moves slowly (Figure 5, "
            "left). The converter therefore samples by arc length. First it computes the arc length "
            "with composite Simpson's rule:"),
          P("s(t) = ∫<sub>0</sub><super>t</super> |B′(u)| du  ≈  (h/3)[f<sub>0</sub> + "
            "4f<sub>1</sub> + 2f<sub>2</sub> + … + 4f<sub>n−1</sub> + f<sub>n</sub>],   n = 32", eq),
          P("Then, for each target length s*, it solves g(t) = s(t) − s* = 0 with "
            "Newton-Raphson. The derivative is exact: g′(t) = |B′(t)|."),
          P("t<sub>k+1</sub> = t<sub>k</sub> − [s(t<sub>k</sub>) − s*] / |B′(t<sub>k</sub>)|,"
            "    t<sub>0</sub> = s*/L,    stop when |g| ≤ 10<super>−9</super>L", eq),
          P("The root is kept inside a bracket [lo, hi]. If a Newton step would leave it, for example "
            "at a cusp where |B′| ≈ 0, a bisection step is taken instead. On the test curve "
            "the method averaged 4.6 iterations per point, with no bisection fallbacks and "
            "quadratic convergence (Figure 5, right)."),
          fig("fig5_resampling.png", W,
              "Left and middle: a cubic Bezier sampled at equal steps in t versus equal arc length. "
              "The spread in spacing drops from 179% to 0.0%. Right: residual of one Newton solve. "
              "The error roughly squares at each step until it passes the tolerance.", 5),
          P("Each segment is split into n<sub>i</sub> = ceil(L<sub>i</sub>/Δ) equal pieces, "
            "so spacing never exceeds the target Δ (default 0.05, or 2.5% of the letter "
            "height). Segment end points are always kept, so corners are sampled exactly and never "
            "cut off."),
          P("5.3 Corners, ordering and normalization", h2),
          bullets([
              "<b>Corners.</b> A vertex where the direction changes by more than 30° (the angle between unit tangents) is flagged <font face='Mono'>CORNER</font>, and so is every stroke end. Servos lag behind fast commands, so the firmware dwells at corners and they stay sharp rather than rounded.",
              "<b>Stroke order.</b> Greedy nearest neighbor: after each stroke, the converter picks the stroke whose nearer end is closest and reverses it if needed. This shortens beam-off travel (e.g. X: 1.33 vs 2.00 in file order).",
              "<b>Normalization.</b> With bounding-box center (c<sub>x</sub>, c<sub>y</sub>) and half-size h = max(width, height)/2: x<sub>n</sub> = (x − c<sub>x</sub>)/h and y<sub>n</sub> = −(y − c<sub>y</sub>)/h. The minus sign converts the SVG's y-down axis to the wall's y-up. The option <font face='Mono'>--fit viewbox</font> normalizes to the viewBox instead, which keeps relative sizes consistent across a set of files.",
          ]),
          P("5.4 Output format for the Nano", h2),
          P("Each point is 5 bytes in flash: x and y as int16 fixed point (1.0 = 10000, which gives "
            "a resolution of 0.0001 of the half-height, far finer than the servos), plus a flag "
            "byte. The flag <font face='Mono'>LP_LASER_ON</font> means the beam is on <i>while moving "
            "into</i> this point, so the first point of every stroke is reached with the beam off. "
            "<font face='Mono'>lp_get()</font> copies a point out of PROGMEM."),
          Preformatted(
              "typedef struct { int16_t x; int16_t y; uint8_t flags; } LaserPoint;  // 5 bytes\n"
              "#define LP_LASER_ON 0x01   LP_STROKE_START 0x02   LP_CORNER 0x04\n\n"
              "static const LaserPoint PATH_M_POINTS[] PROGMEM = {\n"
              "  {  -6667, -10000, LP_STROKE_START },  // stroke 1\n"
              "  {  -6667,  -9500, LP_LASER_ON },\n"
              "  ...", code)]

# ------------------------------------------------------------------ 6 distance
story += [P("6. Adapting to projection distance (hand-off to kinematics)", h1),
          P("At run time the Nano scales a normalized point to millimeters on the wall for a "
            "chosen letter height H:  x = x<sub>n</sub>·k,  y = y<sub>n</sub>·k,  "
            "k = (H/2)/half_height. It then converts (x, y, D) to servo angles. In the demo this "
            "is <font face='Mono'>wallToAngles()</font>, a placeholder built on the ideal geometry "
            "of Figure 2. Reflecting the beam d = (sinφ, 0, −cosφ) off a mirror with "
            "normal n = (0, sinθ, cosθ), using r = d − 2(d·n)n from the "
            "proposal, gives r = (sinφ, cosφ sin2θ, cosφ cos2θ). "
            "Intersecting r with the plane z = D gives:"),
          P("x = D tanφ / cos2θ,     y = D tan2θ     so     θ = ½ atan(y/D),"
            "     φ = atan(x cos2θ / D)", eq),
          P("<b>Why Newton-Raphson comes next.</b> The closed form exists only because this model "
            "puts the laser pivot and the mirror pivot at the same point. On the real build the "
            "beam hits the mirror off its axis (by L·tanφ), the mirror face sits in "
            "front of its pivot, and the laser sits below the mirror. With those offsets, forward "
            "kinematics F(φ, θ) is still easy to write but cannot be inverted by hand. "
            "The planned approach is to solve F(φ, θ) − (x, y) = 0 with 2-D "
            "Newton-Raphson, using the closed form above as the initial guess. The Jacobian "
            "from that solve is the same one the proposal uses for the condition-number "
            "workspace check. Only <font face='Mono'>wallToAngles()</font> has to change."),
          fig("fig6_distance.png", W,
              "Left: angles needed for a 200 mm tall M fall off roughly as 1/D. Right: the "
              "largest letter height that fits all four letters within the servo limits. The "
              "firmware finds it by bisection, which works with any IK.", 6),
          P("<b>Fitting the letters to the hardware.</b> Whether a size fits is decided per point, "
            "so the firmware searches for the largest height that keeps every point within "
            "<font face='Mono'>PAN_LIMIT_DEG</font> and <font face='Mono'>TILT_LIMIT_DEG</font>. "
            "It uses bisection on H, because fits(H) is true below the answer and false above "
            "it. A linear estimate was tried first and overestimated the height that fits by "
            "about 20%, because tan() and the 1/cos2\u03b8 coupling make the angles grow "
            "faster than linearly. Bisection makes "
            "no assumption about the IK, so it keeps working after the Newton solver replaces "
            "the placeholder. The serial command <font face='Mono'>A</font> sets H to the largest "
            "height at which all four letters fit, with a 5% margin, so the four photos match."),
          P("<b>The 1-inch mirror limits pan.</b> Panning slides the spot across the mirror by "
            "L·tanφ, where L is the distance from the laser pivot to the mirror. To "
            "stay on a 25.4 mm mirror with about 1.5 mm margin, the limit is "
            "PAN_LIMIT_DEG = atan(11.2 mm / L). The demo's 25° corresponds to L ≈ 24 mm "
            "and must be updated with the measured L."),
          table([["Serial command", "Effect"],
                 ["D 610", "Set projection distance to 610 mm (2 ft) and report the angle range"],
                 ["H 200", "Set letter height to 200 mm. If it doesn't fit, the largest height that does is reported"],
                 ["A", "Auto-size: largest common height for all paths at the current D (5% margin)"],
                 ["L M", "Select a path by name (M, X, E, T) or index"],
                 ["C", "Dry run: compute every angle and report the extremes, without moving"],
                 ["G  /  G 3", "Draw the selected letter once / three passes"],
                 ["Z  /  O", "Center with the laser on (for alignment) / laser off"]],
                [1.2 * inch, W - 1.2 * inch])]

# ------------------------------------------------------------------ 7 verification
story += [P("7. Verification", h1),
          bullets([
              "<b>Unit tests (17, all passing)</b>: stroke counts; normalization to exactly ±1; spacing never above target; every SVG vertex present and flagged; stroke-start and stroke-end flags; correct y flip; reordering shortens travel; circles and arcs land on the true curve (error below 10<super>−6</super>); equal arc-length spacing on a cubic (spread below 0.2%); the Newton solver's residual stays below tolerance; transforms (translate, rotate, scale, nested); compact arc flags; relative H/V and implicit lineto; hidden elements and defs ignored; Simpson exact on a cubic.",
              "<b>Firmware simulation</b>: the real <font face='Mono'>main.cpp</font> was compiled on a PC against small Arduino/Servo stand-ins (<font face='Mono'>-Wall -Wextra</font>, no warnings). It drew all four letters at D = 2, 5 and 10 ft. Every logged servo pulse was converted back to a wall position through the forward model and compared with the target. The beam on/off state matched at every point. The largest dot error was 1.1 mm at 2 ft and 5.2 mm at 10 ft, which is exactly the 1 µs pulse resolution of <font face='Mono'>writeMicroseconds()</font> (≈ 0.1°).",
              "<b>Not yet verified</b>: the sketch has not been built with the AVR toolchain (PlatformIO was not available here), so the first <font face='Mono'>pio run</font> is the real compile check. The point tables use about 2.1 KB of flash.",
          ]),
          P("For accuracy, the limit is the hardware, not the math. The servo's pulse resolution "
            "(≈ 0.1°) is fine, but a hobby servo's deadband is typically a few "
            "microseconds, roughly 0.3–1°. Because the mirror doubles its angle, "
            "1° of tilt moves the dot about 21 mm at 2 ft. Larger letters, in angle, use "
            "more of the servo's resolution, which is one more reason to use the auto-size "
            "command. Calibrating against measured dots will show the real deadband.")]

# ------------------------------------------------------------------ 8 open items
story += [KeepTogether([P("8. Assumptions and items to verify", h1), table([["Item", "Assumed here", "Action"],
                 ["Laser model", "Not in the CAD; drawn schematically in Figure 1", "Add the laser body to the Fusion model"],
                 ["Servo roles and pins", "Pan (laser) on pin 9, tilt (mirror) on pin 10, laser on pin 3, as in src/main.cpp", "Confirm wiring"],
                 ["Servo zero and direction", "PAN/TILT_ZERO_DEG = 0, SIGN = +1", "Calibrate: Z to aim, then G on a small letter"],
                 ["Pan limit", "25°, i.e. L ≈ 24 mm", "Measure L and set atan(11.2 / L)"],
                 ["Tilt limit", "20°", "Check the mirror mount's mechanical range"],
                 ["Geometry", "Laser and mirror pivots coincide (ideal model)", "Replace wallToAngles() with FK + Newton-Raphson"],
                 ["Laser control", "digitalWrite on pin 3", "Swap setLaser() for the team's existing laser code"],
                 ["Timing", "25 ms per point, 80 ms per corner, 400 ms settle", "Tune on hardware; set the exposure to at least the draw time"]],
                [1.35 * inch, 2.75 * inch, W - 4.1 * inch])]),
          Spacer(1, 6),
          P("<b>Note on the existing <font face='Mono'>src/345_ik.cpp</font>.</b> It sets both "
            "angles to atan(coordinate/D). That is right for the laser's pan, but the mirror's "
            "tilt must be half of that, because the mirror doubles the beam's deflection. "
            "Unchanged, vertical positions would come out about twice as large as intended. "
            "That code and the main project's <font face='Mono'>src/</font> were left untouched. "
            "The demo is a separate PlatformIO project.")]

# ------------------------------------------------------------------ 9 how to run
story += [P("9. How to run", h1),
          Preformatted(
              "cd svg_pipeline\n"
              "python svg_to_path.py svg/M.svg svg/X.svg svg/E.svg svg/T.svg --out generated --plot --csv\n"
              "python -m unittest discover -s tests -v        # converter tests\n\n"
              "# Nano: open svg_pipeline/arduino/laser_letters_demo in PlatformIO, Upload, then\n"
              "# in the serial monitor (9600 baud):\n"
              "D 610      # wall is 2 ft away\n"
              "A          # largest size all four letters fit\n"
              "L M        # select M, start the long exposure, then\n"
              "G\n\n"
              "# From other Python code (e.g. the kinematics model):\n"
              "from svg_to_path import svg_to_laser_path\n"
              "path = svg_to_laser_path('svg/M.svg')\n"
              "for x_mm, y_mm, flags in path.scaled(height_mm=200): ...", code),
          P("To draw something new, make a single-line SVG (in Inkscape, draw with the pen tool "
            "and leave the fill empty), add it to the converter command, and select it with "
            "<font face='Mono'>L &lt;name&gt;</font>. Text must be converted to paths first, and a "
            "single-line (engraving) font gives much better results than outlines.")]

out = os.path.join(HERE, "WRITEUP.pdf")
doc = SimpleDocTemplate(out, pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                        topMargin=0.8 * inch, bottomMargin=0.85 * inch,
                        title="Laser Projector: SVG to Laser Path", author="MXET 345 team")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("wrote", out)
