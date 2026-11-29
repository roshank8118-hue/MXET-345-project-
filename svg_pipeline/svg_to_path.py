#!/usr/bin/env python3
"""
svg_to_path.py - SVG -> laser vector path converter (MXET 345 laser projector)
===============================================================================

Turns a single-line SVG drawing (e.g. the letters M, X, E, T in ./svg) into an
ordered list of points that the laser should visit, and writes that list out
as an Arduino header the Nano can store in flash (PROGMEM).

The output is deliberately *distance independent*: every point is expressed in
normalized units, centered on (0, 0), with the larger dimension of the drawing
spanning [-1, 1].  The projection distance D and the physical letter size are
applied later (on the Nano or in the kinematics code), so the same files work
whether the wall is 2 ft or 10 ft away.

Pipeline
--------
1. Parse      <path>, <line>, <polyline>, <polygon>, <rect>, <circle>, <ellipse>
              (all path commands incl. arcs; group/element transforms applied).
2. Resample   every segment at (almost) equal arc-length spacing.  Curved
              segments use composite Simpson's rule for arc length and
              Newton-Raphson (bisection-safeguarded) to invert s(t) = target.
              Segment end points are always kept, so sharp corners stay sharp.
3. Order      strokes greedily (nearest next stroke, reversing it if that end
              is closer) to keep the laser-off travel moves short.
4. Normalize  flip SVG's y-down axis to wall y-up, center, scale to [-1, 1].
5. Emit       Arduino header(s), CSV, and optional preview PNG.

Point flags (bit field, same values in Python and C):
    LASER_ON     (0x01) beam is ON while moving *into* this point
    STROKE_START (0x02) first point of a stroke (reached with the beam OFF)
    CORNER       (0x04) original vertex with a sharp direction change, or a
                        stroke end; firmware can dwell here so the servo
                        actually reaches the corner before turning.

Usage
-----
    python svg_to_path.py svg/M.svg svg/X.svg svg/E.svg svg/T.svg --out generated --plot
    python svg_to_path.py svg/*.svg --spacing 0.03 --csv

As a module (e.g. from the kinematics / serial-streaming code):
    from svg_to_path import svg_to_laser_path
    path = svg_to_laser_path("svg/M.svg")
    for x_mm, y_mm, flags in path.scaled(height_mm=200):
        ...

Only the Python standard library is required; matplotlib is needed only for
--plot.
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

__version__ = "1.0"

Point = Tuple[float, float]

# Flag bits - keep in sync with LP_* in laser_path.h (written by this script).
LASER_ON = 0x01
STROKE_START = 0x02
CORNER = 0x04

# Fixed-point scale used in the Arduino header (int16: 1.0 -> 10000).
FIXED_SCALE = 10000


# =============================================================================
# 2-D affine transforms   (a, b, c, d, e, f):  x' = a*x + c*y + e
#                                              y' = b*x + d*y + f
# =============================================================================
Matrix = Tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def mat_mul(m1: Matrix, m2: Matrix) -> Matrix:
    """Return m1 * m2  (m2 is applied first, then m1)."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (a1 * a2 + c1 * b2,
            b1 * a2 + d1 * b2,
            a1 * c2 + c1 * d2,
            b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1,
            b1 * e2 + d1 * f2 + f1)


def mat_apply(m: Matrix, p: Point) -> Point:
    a, b, c, d, e, f = m
    return (a * p[0] + c * p[1] + e, b * p[0] + d * p[1] + f)


def mat_apply_vec(m: Matrix, v: Point) -> Point:
    """Apply only the linear part (for derivatives / tangent vectors)."""
    a, b, c, d, _, _ = m
    return (a * v[0] + c * v[1], b * v[0] + d * v[1])


_NUM_RE = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
_TRANSFORM_RE = re.compile(r"(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)")


def parse_transform(text: Optional[str]) -> Matrix:
    """Parse an SVG transform attribute into a single affine matrix."""
    m = IDENTITY
    if not text:
        return m
    for name, args in _TRANSFORM_RE.findall(text):
        v = [float(x) for x in _NUM_RE.findall(args)]
        if name == "matrix" and len(v) == 6:
            t = tuple(v)
        elif name == "translate":
            t = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0.0)
        elif name == "scale":
            sx = v[0]
            sy = v[1] if len(v) > 1 else sx
            t = (sx, 0, 0, sy, 0, 0)
        elif name == "rotate":
            ang = math.radians(v[0])
            ca, sa = math.cos(ang), math.sin(ang)
            t = (ca, sa, -sa, ca, 0, 0)
            if len(v) == 3:  # rotate(a, cx, cy) = translate(c) rotate(a) translate(-c)
                cx, cy = v[1], v[2]
                t = mat_mul((1, 0, 0, 1, cx, cy), mat_mul(t, (1, 0, 0, 1, -cx, -cy)))
        elif name == "skewX":
            t = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == "skewY":
            t = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        else:
            continue
        m = mat_mul(m, t)  # SVG lists transforms outer-first
    return m


# =============================================================================
# Segments.  Each provides point(t) and deriv(t) for t in [0, 1] in its own
# coordinates; Segment.transform turns them into document coordinates.
# =============================================================================
class Segment:
    transform: Matrix = IDENTITY
    is_straight = False

    def _p(self, t: float) -> Point:
        raise NotImplementedError

    def _d(self, t: float) -> Point:
        raise NotImplementedError

    def point(self, t: float) -> Point:
        return mat_apply(self.transform, self._p(t))

    def deriv(self, t: float) -> Point:
        return mat_apply_vec(self.transform, self._d(t))

    def speed(self, t: float) -> float:
        dx, dy = self.deriv(t)
        return math.hypot(dx, dy)


class Line(Segment):
    is_straight = True

    def __init__(self, p0: Point, p1: Point):
        self.p0, self.p1 = p0, p1

    def _p(self, t):
        return (self.p0[0] + t * (self.p1[0] - self.p0[0]),
                self.p0[1] + t * (self.p1[1] - self.p0[1]))

    def _d(self, t):
        return (self.p1[0] - self.p0[0], self.p1[1] - self.p0[1])


class QuadBezier(Segment):
    def __init__(self, p0, p1, p2):
        self.p = (p0, p1, p2)

    def _p(self, t):
        (x0, y0), (x1, y1), (x2, y2) = self.p
        u = 1 - t
        return (u * u * x0 + 2 * u * t * x1 + t * t * x2,
                u * u * y0 + 2 * u * t * y1 + t * t * y2)

    def _d(self, t):
        (x0, y0), (x1, y1), (x2, y2) = self.p
        u = 1 - t
        return (2 * u * (x1 - x0) + 2 * t * (x2 - x1),
                2 * u * (y1 - y0) + 2 * t * (y2 - y1))


class CubicBezier(Segment):
    def __init__(self, p0, p1, p2, p3):
        self.p = (p0, p1, p2, p3)

    def _p(self, t):
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = self.p
        u = 1 - t
        a, b, c, d = u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3
        return (a * x0 + b * x1 + c * x2 + d * x3,
                a * y0 + b * y1 + c * y2 + d * y3)

    def _d(self, t):
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = self.p
        u = 1 - t
        return (3 * u * u * (x1 - x0) + 6 * u * t * (x2 - x1) + 3 * t * t * (x3 - x2),
                3 * u * u * (y1 - y0) + 6 * u * t * (y2 - y1) + 3 * t * t * (y3 - y2))


class EllipticalArc(Segment):
    """Ellipse arc in center parameterization: angle = th0 + t*dth."""

    def __init__(self, cx, cy, rx, ry, phi, th0, dth):
        self.cx, self.cy, self.rx, self.ry = cx, cy, rx, ry
        self.cp, self.sp = math.cos(phi), math.sin(phi)
        self.th0, self.dth = th0, dth

    def _p(self, t):
        th = self.th0 + t * self.dth
        x, y = self.rx * math.cos(th), self.ry * math.sin(th)
        return (self.cx + self.cp * x - self.sp * y, self.cy + self.sp * x + self.cp * y)

    def _d(self, t):
        th = self.th0 + t * self.dth
        x, y = -self.rx * math.sin(th) * self.dth, self.ry * math.cos(th) * self.dth
        return (self.cp * x - self.sp * y, self.sp * x + self.cp * y)


def arc_from_endpoints(p0: Point, rx: float, ry: float, phi_deg: float,
                       large: bool, sweep: bool, p1: Point) -> Optional[Segment]:
    """SVG 'A' command -> EllipticalArc (SVG 1.1 spec, appendix F.6.5)."""
    if p0 == p1:
        return None
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        return Line(p0, p1)
    phi = math.radians(phi_deg % 360)
    cp, sp = math.cos(phi), math.sin(phi)
    dx2, dy2 = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1p = cp * dx2 + sp * dy2
    y1p = -sp * dx2 + cp * dy2
    lam = (x1p / rx) ** 2 + (y1p / ry) ** 2
    if lam > 1:  # radii too small -> scale up (spec F.6.6)
        s = math.sqrt(lam)
        rx, ry = rx * s, ry * s
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        coef = -coef
    cxp, cyp = coef * rx * y1p / ry, -coef * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (p0[0] + p1[0]) / 2
    cy = sp * cxp + cp * cyp + (p0[1] + p1[1]) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    th0 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dth = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dth > 0:
        dth -= 2 * math.pi
    elif sweep and dth < 0:
        dth += 2 * math.pi
    return EllipticalArc(cx, cy, rx, ry, phi, th0, dth)


# =============================================================================
# Numerical methods: arc length (composite Simpson) and its inverse (Newton)
# =============================================================================
def simpson(f, a: float, b: float, n: int = 32) -> float:
    """Composite Simpson's 1/3 rule with n (even) sub-intervals."""
    if b == a:
        return 0.0
    if n % 2:
        n += 1
    h = (b - a) / n
    total = f(a) + f(b)
    for i in range(1, n):
        total += (4 if i % 2 else 2) * f(a + i * h)
    return total * h / 3.0


def arc_length(seg: Segment, t: float = 1.0, n: int = 32) -> float:
    """s(t) = integral_0^t |B'(u)| du."""
    if seg.is_straight:
        return seg.speed(0.0) * t
    return simpson(seg.speed, 0.0, t, n)


@dataclass
class SolverStats:
    """Bookkeeping so the write-up can report how the root finder behaved."""
    solves: int = 0
    newton_iters: int = 0
    bisect_steps: int = 0
    max_iters: int = 0
    max_residual: float = 0.0

    def as_dict(self) -> Dict[str, float]:
        avg = self.newton_iters / self.solves if self.solves else 0.0
        return {"solves": self.solves, "avg_newton_iters": round(avg, 2),
                "max_iters": self.max_iters, "bisection_fallbacks": self.bisect_steps,
                "max_residual": self.max_residual}


def t_at_length(seg: Segment, target: float, total: float, stats: SolverStats,
                tol: float = 1e-9, max_iter: int = 30) -> float:
    """Solve g(t) = s(t) - target = 0 for t in [0, 1].

    Newton-Raphson: t_{k+1} = t_k - g(t_k) / g'(t_k), with g'(t) = |B'(t)|.
    The root is kept inside a bracket [lo, hi]; if a Newton step leaves the
    bracket (or |B'| ~ 0 at a cusp) we take a bisection step instead.
    """
    if seg.is_straight:
        return target / total if total else 0.0
    lo, hi = 0.0, 1.0
    t = target / total  # good initial guess: arc length ~ proportional to t
    it = 0
    g = 0.0
    for it in range(1, max_iter + 1):
        g = arc_length(seg, t) - target
        if abs(g) <= tol * max(total, 1e-12):
            break
        if g > 0:
            hi = t
        else:
            lo = t
        dg = seg.speed(t)
        t_new = t - g / dg if dg > 1e-12 else -1.0
        if not (lo < t_new < hi):
            t_new = 0.5 * (lo + hi)
            stats.bisect_steps += 1
        t = t_new
    stats.solves += 1
    stats.newton_iters += it
    stats.max_iters = max(stats.max_iters, it)
    stats.max_residual = max(stats.max_residual, abs(g) / max(total, 1e-12))
    return t


# =============================================================================
# SVG parsing
# =============================================================================
class _PathTokenizer:
    """Reads numbers and single-character arc flags from an SVG path 'd'."""

    _cmd = set("MmLlHhVvCcSsQqTtAaZz")

    def __init__(self, d: str):
        self.s, self.i = d, 0

    def _skip(self):
        while self.i < len(self.s) and (self.s[self.i].isspace() or self.s[self.i] == ","):
            self.i += 1

    def peek_command(self) -> Optional[str]:
        self._skip()
        if self.i < len(self.s) and self.s[self.i] in self._cmd:
            return self.s[self.i]
        return None

    def command(self) -> Optional[str]:
        c = self.peek_command()
        if c:
            self.i += 1
        return c

    def has_number(self) -> bool:
        self._skip()
        return bool(self.i < len(self.s) and _NUM_RE.match(self.s, self.i))

    def number(self) -> float:
        self._skip()
        m = _NUM_RE.match(self.s, self.i)
        if not m:
            raise ValueError("Expected a number at position %d in path data: %r"
                             % (self.i, self.s[self.i:self.i + 20]))
        self.i = m.end()
        return float(m.group())

    def flag(self) -> bool:
        self._skip()
        ch = self.s[self.i] if self.i < len(self.s) else ""
        if ch not in "01":
            raise ValueError("Expected arc flag 0/1 at position %d" % self.i)
        self.i += 1
        return ch == "1"

    def done(self) -> bool:
        self._skip()
        return self.i >= len(self.s)


def parse_path_d(d: str) -> List[List[Segment]]:
    """Parse path data into a list of subpaths (each a list of segments)."""
    tok = _PathTokenizer(d)
    subpaths: List[List[Segment]] = []
    cur: List[Segment] = []
    pos: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    last_ctrl: Optional[Point] = None
    last_cmd = ""
    cmd = None

    def flush():
        nonlocal cur
        if cur:
            subpaths.append(cur)
        cur = []

    while not tok.done():
        c = tok.command()
        if c is None:
            if cmd is None:
                raise ValueError("Path data must start with a command")
            # implicit repetition; after M/m, repeats are L/l
            c = {"M": "L", "m": "l"}.get(cmd, cmd)
        else:
            if c not in "Zz" and not tok.has_number():
                raise ValueError("Command %r has no arguments" % c)
        cmd = c
        rel = c.islower()
        C = c.upper()
        ox, oy = pos if rel else (0.0, 0.0)

        if C == "M":
            flush()
            pos = (ox + tok.number(), oy + tok.number())
            start = pos
            last_ctrl = None
        elif C == "L":
            p = (ox + tok.number(), oy + tok.number())
            cur.append(Line(pos, p))
            pos, last_ctrl = p, None
        elif C == "H":
            x = tok.number() + (pos[0] if rel else 0.0)
            p = (x, pos[1])
            cur.append(Line(pos, p))
            pos, last_ctrl = p, None
        elif C == "V":
            y = tok.number() + (pos[1] if rel else 0.0)
            p = (pos[0], y)
            cur.append(Line(pos, p))
            pos, last_ctrl = p, None
        elif C == "C":
            p1 = (ox + tok.number(), oy + tok.number())
            p2 = (ox + tok.number(), oy + tok.number())
            p3 = (ox + tok.number(), oy + tok.number())
            cur.append(CubicBezier(pos, p1, p2, p3))
            pos, last_ctrl = p3, p2
        elif C == "S":
            p1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) \
                if last_cmd in "CcSs" and last_ctrl else pos
            p2 = (ox + tok.number(), oy + tok.number())
            p3 = (ox + tok.number(), oy + tok.number())
            cur.append(CubicBezier(pos, p1, p2, p3))
            pos, last_ctrl = p3, p2
        elif C == "Q":
            p1 = (ox + tok.number(), oy + tok.number())
            p2 = (ox + tok.number(), oy + tok.number())
            cur.append(QuadBezier(pos, p1, p2))
            pos, last_ctrl = p2, p1
        elif C == "T":
            p1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) \
                if last_cmd in "QqTt" and last_ctrl else pos
            p2 = (ox + tok.number(), oy + tok.number())
            cur.append(QuadBezier(pos, p1, p2))
            pos, last_ctrl = p2, p1
        elif C == "A":
            rx, ry, phi = tok.number(), tok.number(), tok.number()
            large, sweep = tok.flag(), tok.flag()
            p = (ox + tok.number(), oy + tok.number())
            seg = arc_from_endpoints(pos, rx, ry, phi, large, sweep, p)
            if seg:
                cur.append(seg)
            pos, last_ctrl = p, None
        elif C == "Z":
            if pos != start:
                cur.append(Line(pos, start))
            pos, last_ctrl = start, None
            flush()
        last_cmd = c
    flush()
    return subpaths


def _num(el: ET.Element, name: str, default: float = 0.0) -> float:
    v = el.get(name)
    if v is None:
        return default
    m = _NUM_RE.match(v.strip())
    return float(m.group()) if m else default


def _points_attr(text: str) -> List[Point]:
    v = [float(x) for x in _NUM_RE.findall(text or "")]
    return list(zip(v[0::2], v[1::2]))


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


_SKIP_CONTAINERS = {"defs", "clipPath", "mask", "symbol", "marker", "pattern",
                    "metadata", "title", "desc", "style", "script"}


def _element_subpaths(el: ET.Element, tag: str) -> List[List[Segment]]:
    if tag == "path":
        return parse_path_d(el.get("d", ""))
    if tag == "line":
        return [[Line((_num(el, "x1"), _num(el, "y1")), (_num(el, "x2"), _num(el, "y2")))]]
    if tag in ("polyline", "polygon"):
        pts = _points_attr(el.get("points", ""))
        if tag == "polygon" and pts and pts[0] != pts[-1]:
            pts.append(pts[0])
        segs = [Line(a, b) for a, b in zip(pts, pts[1:]) if a != b]
        return [segs] if segs else []
    if tag == "rect":
        x, y, w, h = _num(el, "x"), _num(el, "y"), _num(el, "width"), _num(el, "height")
        if w <= 0 or h <= 0:
            return []
        c = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
        return [[Line(a, b) for a, b in zip(c, c[1:])]]
    if tag in ("circle", "ellipse"):
        cx, cy = _num(el, "cx"), _num(el, "cy")
        if tag == "circle":
            rx = ry = _num(el, "r")
        else:
            rx, ry = _num(el, "rx"), _num(el, "ry")
        if rx <= 0 or ry <= 0:
            return []
        # two half arcs, starting at the right-most point
        return [[EllipticalArc(cx, cy, rx, ry, 0.0, 0.0, math.pi),
                 EllipticalArc(cx, cy, rx, ry, 0.0, math.pi, math.pi)]]
    return []


def load_svg(svg_file: str) -> Tuple[List[List[Segment]], Optional[Tuple[float, float, float, float]]]:
    """Return (strokes, viewBox).  Each stroke is a list of connected segments
    already mapped into document coordinates."""
    root = ET.parse(svg_file).getroot()
    vb = None
    if root.get("viewBox"):
        v = [float(x) for x in _NUM_RE.findall(root.get("viewBox"))]
        if len(v) == 4:
            vb = (v[0], v[1], v[2], v[3])
    strokes: List[List[Segment]] = []
    warnings: List[str] = []

    def walk(el: ET.Element, m: Matrix):
        tag = _local(el.tag)
        if tag in _SKIP_CONTAINERS:
            return
        style = el.get("style", "")
        if el.get("display") == "none" or "display:none" in style.replace(" ", ""):
            return
        m = mat_mul(m, parse_transform(el.get("transform")))
        if tag == "use":
            warnings.append("<use> elements are not supported - use 'Object to Path' / unlink clones first")
        if tag == "text":
            warnings.append("<text> is ignored - convert text to paths (or single-line font) first")
            return
        for sp in _element_subpaths(el, tag):
            for seg in sp:
                seg.transform = m
            strokes.append(sp)
        for child in el:
            walk(child, m)

    walk(root, IDENTITY)
    for w in sorted(set(warnings)):
        print("warning: %s: %s" % (os.path.basename(svg_file), w), file=sys.stderr)
    if not strokes:
        raise ValueError("%s contains no drawable geometry" % svg_file)
    return strokes, vb


# =============================================================================
# Resampling, ordering, normalization
# =============================================================================
@dataclass
class PathPoint:
    x: float           # normalized wall coordinate, +x = right
    y: float           # normalized wall coordinate, +y = up
    flags: int
    stroke: int        # index of the stroke this point belongs to

    @property
    def laser(self) -> bool:
        return bool(self.flags & LASER_ON)


@dataclass
class LaserPath:
    name: str
    source: str
    points: List[PathPoint]
    half_width: float          # extent of the drawing in normalized units
    half_height: float
    spacing: float             # target normalized point spacing
    solver: Dict[str, float] = field(default_factory=dict)

    # ---- convenient summaries ------------------------------------------------
    @property
    def n_strokes(self) -> int:
        return len({p.stroke for p in self.points})

    def lengths(self) -> Tuple[float, float]:
        """(drawn length, laser-off travel length) in normalized units."""
        drawn = travel = 0.0
        for a, b in zip(self.points, self.points[1:]):
            d = math.hypot(b.x - a.x, b.y - a.y)
            if b.flags & LASER_ON:
                drawn += d
            else:
                travel += d
        return drawn, travel

    def scaled(self, height_mm: float) -> List[Tuple[float, float, int]]:
        """Points in millimetres on the wall for a drawing `height_mm` tall,
        centered on the spot the beam hits at its neutral position."""
        k = (height_mm / 2.0) / self.half_height
        return [(p.x * k, p.y * k, p.flags) for p in self.points]


def _bbox(strokes: Sequence[Sequence[Segment]], n: int = 64) -> Tuple[float, float, float, float]:
    xs: List[float] = []
    ys: List[float] = []
    for st in strokes:
        for seg in st:
            k = 1 if seg.is_straight else n
            for i in range(k + 1):
                x, y = seg.point(i / k)
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def _unit(v: Point) -> Point:
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n) if n > 1e-15 else (0.0, 0.0)


def resample_stroke(stroke: Sequence[Segment], spacing: float, corner_deg: float,
                    stats: SolverStats) -> List[Tuple[Point, bool]]:
    """Return [(point, is_corner), ...] spaced <= `spacing` along the stroke.
    Segment end points are always included (corners are never cut)."""
    segs = [s for s in stroke if arc_length(s) > 1e-12]
    if not segs:
        return []
    out: List[Tuple[Point, bool]] = [(segs[0].point(0.0), False)]
    cos_lim = math.cos(math.radians(corner_deg))
    for k, seg in enumerate(segs):
        L = arc_length(seg, 1.0, n=64)
        n = max(1, int(math.ceil(L / spacing - 1e-9)))
        for i in range(1, n + 1):
            if i == n:
                t = 1.0
            else:
                t = t_at_length(seg, L * i / n, L, stats)
            out.append((seg.point(t), False))
        # corner test at the junction with the next segment
        if k + 1 < len(segs):
            a = _unit(seg.deriv(1.0))
            b = _unit(segs[k + 1].deriv(0.0))
            if a[0] * b[0] + a[1] * b[1] < cos_lim:
                out[-1] = (out[-1][0], True)
    return out


def order_strokes(strokes: List[List[Tuple[Point, bool]]], allow_reverse: bool = True
                  ) -> List[List[Tuple[Point, bool]]]:
    """Greedy nearest-neighbour ordering, starting with the first stroke in the
    file (kept in its drawn direction)."""
    remaining = [s for s in strokes if s]
    if not remaining:
        return []
    ordered = [remaining.pop(0)]
    while remaining:
        end = ordered[-1][-1][0]
        best = None
        for idx, s in enumerate(remaining):
            for rev in ((False, True) if allow_reverse else (False,)):
                p = s[-1][0] if rev else s[0][0]
                d = math.hypot(p[0] - end[0], p[1] - end[1])
                if best is None or d < best[0] - 1e-12:
                    best = (d, idx, rev)
        _, idx, rev = best
        s = remaining.pop(idx)
        if rev:
            s = list(reversed(s))
        ordered.append(s)
    return ordered


def svg_to_laser_path(svg_file: str, spacing: float = 0.05, corner_deg: float = 30.0,
                      fit: str = "content", reorder: bool = True,
                      allow_reverse: bool = True, name: Optional[str] = None) -> LaserPath:
    """Convert one SVG file into a normalized LaserPath.

    spacing     max distance between consecutive points, in normalized units
                (the drawing's larger half-extent is 1.0, so 0.05 = 2.5 % of
                its full size).
    corner_deg  direction change above which a vertex is flagged CORNER.
    fit         'content' - normalize to the drawing's own bounding box
                'viewbox' - normalize to the SVG viewBox (keeps relative sizes
                            and positions consistent across several files)
    """
    if spacing <= 0:
        raise ValueError("spacing must be > 0")
    strokes, vb = load_svg(svg_file)

    if fit == "viewbox" and vb:
        x0, y0, x1, y1 = vb[0], vb[1], vb[0] + vb[2], vb[1] + vb[3]
    else:
        x0, y0, x1, y1 = _bbox(strokes)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    half = max(x1 - x0, y1 - y0) / 2.0
    if half <= 0:
        raise ValueError("%s: drawing has zero size" % svg_file)
    scale = 1.0 / half
    spacing_doc = spacing / scale  # spacing expressed in SVG units

    stats = SolverStats()
    sampled = [resample_stroke(s, spacing_doc, corner_deg, stats) for s in strokes]
    sampled = order_strokes(sampled, allow_reverse) if reorder else [s for s in sampled if s]

    pts: List[PathPoint] = []
    for si, s in enumerate(sampled):
        for j, ((x, y), corner) in enumerate(s):
            nx = (x - cx) * scale
            ny = -(y - cy) * scale  # SVG y points down; wall y points up
            if j == len(s) - 1:
                corner = True  # stroke end: let the servo arrive before the beam goes off
            flags = (STROKE_START if j == 0 else LASER_ON) | (CORNER if corner else 0)
            pts.append(PathPoint(nx, ny, flags, si))

    hw = max(abs(p.x) for p in pts)
    hh = max(abs(p.y) for p in pts)
    if fit == "viewbox" and vb:
        hw, hh = (x1 - x0) / 2.0 * scale, (y1 - y0) / 2.0 * scale
    stem = os.path.splitext(os.path.basename(svg_file))[0]
    return LaserPath(name or stem, svg_file, pts, hw, hh, spacing, stats.as_dict())


# =============================================================================
# Writers
# =============================================================================
LASER_PATH_H = r"""// laser_path.h - shared types for paths generated by svg_to_path.py
// AUTO-GENERATED by svg_to_path.py v%(version)s - edit the generator, not this file.
#pragma once
#include <stdint.h>

#if defined(__AVR__)
  #include <avr/pgmspace.h>
#else  // host builds / other cores: flash and RAM share an address space
  #include <string.h>
  #ifndef PROGMEM
    #define PROGMEM
  #endif
  #ifndef memcpy_P
    #define memcpy_P memcpy
  #endif
#endif

// Coordinates are normalized: the drawing is centered on (0,0) and its larger
// half-extent is 1.0, stored as int16 fixed point (1.0 == LP_SCALE).
// +x = right, +y = up, as seen when facing the wall.
#define LP_SCALE %(scale)d

// Point flags
#define LP_LASER_ON     0x%(laser)02X  // beam ON while moving into this point
#define LP_STROKE_START 0x%(start)02X  // first point of a stroke (approach with beam OFF)
#define LP_CORNER       0x%(corner)02X  // sharp vertex or stroke end: dwell before moving on

typedef struct {
  int16_t x;      // normalized x * LP_SCALE
  int16_t y;      // normalized y * LP_SCALE
  uint8_t flags;  // LP_* bits
} LaserPoint;     // 5 bytes on AVR, stored in flash

typedef struct {
  const char       *name;
  const LaserPoint *points;      // PROGMEM array
  uint16_t          count;
  int16_t           half_width;  // drawing extent, same fixed-point units
  int16_t           half_height;
} LaserPath;

// Copy point i of a path out of flash.
static inline LaserPoint lp_get(const LaserPath *path, uint16_t i) {
  LaserPoint p;
  memcpy_P(&p, &path->points[i], sizeof(LaserPoint));
  return p;
}

// Fixed point -> float in normalized units.
static inline float lp_unit(int16_t v) { return (float)v / (float)LP_SCALE; }
"""


def c_identifier(name: str) -> str:
    s = re.sub(r"[^0-9A-Za-z_]", "_", name).upper()
    return ("P_" + s) if s[:1].isdigit() else s


def _fx(v: float) -> int:
    return int(round(max(-3.2, min(3.2, v)) * FIXED_SCALE))


def write_shared_header(out_dir: str) -> str:
    path = os.path.join(out_dir, "laser_path.h")
    with open(path, "w", newline="\n") as f:
        f.write(LASER_PATH_H % {"version": __version__, "scale": FIXED_SCALE,
                                "laser": LASER_ON, "start": STROKE_START, "corner": CORNER})
    return path


def write_arduino_header(lp: LaserPath, out_dir: str) -> str:
    """Write path_<NAME>.h containing a PROGMEM LaserPoint array + LaserPath."""
    ident = c_identifier(lp.name)
    fname = os.path.join(out_dir, "path_%s.h" % ident)
    drawn, travel = lp.lengths()
    flag_names = [(LASER_ON, "LP_LASER_ON"), (STROKE_START, "LP_STROKE_START"), (CORNER, "LP_CORNER")]
    lines = [
        "// path_%s.h - laser path for \"%s\"" % (ident, lp.name),
        "// AUTO-GENERATED by svg_to_path.py v%s from %s - do not edit by hand."
        % (__version__, os.path.basename(lp.source)),
        "//   points: %d   strokes: %d   spacing: %.3f (normalized)" % (len(lp.points), lp.n_strokes, lp.spacing),
        "//   drawn length: %.3f   laser-off travel: %.3f (normalized units)" % (drawn, travel),
        "//   flash used by the point table: %d bytes" % (5 * len(lp.points)),
        "#pragma once",
        "#include \"laser_path.h\"",
        "",
        "static const LaserPoint PATH_%s_POINTS[] PROGMEM = {" % ident,
        "  //    x,      y,  flags",
    ]
    for i, p in enumerate(lp.points):
        names = [n for bit, n in flag_names if p.flags & bit]
        lines.append("  { %6d, %6d, %s },%s" % (
            _fx(p.x), _fx(p.y), " | ".join(names) if names else "0",
            "  // stroke %d" % (p.stroke + 1) if p.flags & STROKE_START else ""))
    lines += [
        "};",
        "",
        "static const LaserPath PATH_%s = {" % ident,
        "  \"%s\", PATH_%s_POINTS," % (lp.name.replace("\\", "\\\\").replace("\"", "\\\""), ident),
        "  (uint16_t)(sizeof(PATH_%s_POINTS) / sizeof(LaserPoint))," % ident,
        "  %d, %d  // half_width, half_height" % (_fx(lp.half_width), _fx(lp.half_height)),
        "};",
        "",
    ]
    with open(fname, "w", newline="\n") as f:
        f.write("\n".join(lines))
    return fname


def write_index_header(paths: Sequence[LaserPath], out_dir: str,
                       filename: str = "laser_paths.h") -> str:
    """One header that pulls in every generated path plus a lookup table."""
    fname = os.path.join(out_dir, filename)
    idents = [c_identifier(p.name) for p in paths]
    lines = ["// %s - all generated laser paths" % filename,
             "// AUTO-GENERATED by svg_to_path.py v%s - do not edit by hand." % __version__,
             "#pragma once",
             "#include \"laser_path.h\""]
    lines += ["#include \"path_%s.h\"" % i for i in idents]
    lines += ["",
              "static const LaserPath *const ALL_PATHS[] = {",
              "  " + ", ".join("&PATH_%s" % i for i in idents),
              "};",
              "static const uint8_t ALL_PATHS_COUNT = %d;" % len(idents),
              ""]
    with open(fname, "w", newline="\n") as f:
        f.write("\n".join(lines))
    return fname


def write_csv(lp: LaserPath, out_dir: str) -> str:
    fname = os.path.join(out_dir, "path_%s.csv" % c_identifier(lp.name))
    with open(fname, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["index", "x_norm", "y_norm", "laser_on", "stroke_start", "corner", "stroke"])
        for i, p in enumerate(lp.points):
            w.writerow([i, "%.5f" % p.x, "%.5f" % p.y, int(bool(p.flags & LASER_ON)),
                        int(bool(p.flags & STROKE_START)), int(bool(p.flags & CORNER)), p.stroke + 1])
    return fname


def plot_preview(lp: LaserPath, png_file: str, ax=None, annotate: bool = True):
    """Preview: beam-on strokes solid, beam-off travel dashed, samples as dots."""
    import matplotlib
    if ax is None:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    own = ax is None
    if own:
        fig, ax = plt.subplots(figsize=(3.2, 4.0), dpi=150)
    pts = lp.points
    for a, b in zip(pts, pts[1:]):
        if b.flags & LASER_ON:
            ax.plot([a.x, b.x], [a.y, b.y], color="#c8102e", lw=3.0, solid_capstyle="round", zorder=2)
        else:
            ax.plot([a.x, b.x], [a.y, b.y], color="#7a7a7a", lw=1.0, ls=(0, (3, 2)), zorder=1)
    ax.scatter([p.x for p in pts], [p.y for p in pts], s=1.5, color="#1f1f1f", zorder=3)
    cs = [p for p in pts if p.flags & CORNER]
    ax.scatter([p.x for p in cs], [p.y for p in cs], s=22, facecolors="none",
               edgecolors="#1f5fbf", lw=0.9, zorder=4)
    if annotate:
        for p in pts:
            if p.flags & STROKE_START:
                ax.scatter([p.x], [p.y], s=40, marker="o", color="#2e8b57", zorder=5)
                ax.annotate(str(p.stroke + 1), (p.x, p.y), xytext=(5, 4),
                            textcoords="offset points", fontsize=8, color="#2e8b57",
                            fontweight="bold")
    ax.set_aspect("equal")
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.15, 1.15)
    ax.grid(True, lw=0.3, color="#dddddd")
    ax.set_title("%s  (%d points, %d stroke%s)" % (lp.name, len(pts), lp.n_strokes,
                                                    "" if lp.n_strokes == 1 else "s"), fontsize=9)
    ax.tick_params(labelsize=7)
    if own:
        fig.tight_layout()
        fig.savefig(png_file)
        plt.close(fig)
    return png_file


# =============================================================================
# CLI
# =============================================================================
def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Convert single-line SVG drawings into laser paths "
                                             "and Arduino (PROGMEM) headers.")
    ap.add_argument("svgs", nargs="+", help="input SVG file(s)")
    ap.add_argument("--out", default="generated", help="output folder (default: generated)")
    ap.add_argument("--spacing", type=float, default=0.05,
                    help="max point spacing in normalized units (default 0.05)")
    ap.add_argument("--corner-angle", type=float, default=30.0,
                    help="direction change (deg) that marks a CORNER point (default 30)")
    ap.add_argument("--fit", choices=["content", "viewbox"], default="content",
                    help="normalize to drawing bounds or to the SVG viewBox (default content)")
    ap.add_argument("--keep-order", action="store_true", help="keep strokes in file order")
    ap.add_argument("--no-reverse", action="store_true", help="never reverse a stroke's direction")
    ap.add_argument("--csv", action="store_true", help="also write path_<NAME>.csv")
    ap.add_argument("--plot", action="store_true", help="also write path_<NAME>.png (needs matplotlib)")
    ap.add_argument("--index", default="laser_paths.h", help="name of the combined header")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    write_shared_header(args.out)
    paths: List[LaserPath] = []
    for svg in args.svgs:
        lp = svg_to_laser_path(svg, spacing=args.spacing, corner_deg=args.corner_angle,
                               fit=args.fit, reorder=not args.keep_order,
                               allow_reverse=not args.no_reverse)
        paths.append(lp)
        h = write_arduino_header(lp, args.out)
        extra = []
        if args.csv:
            extra.append(os.path.basename(write_csv(lp, args.out)))
        if args.plot:
            extra.append(os.path.basename(plot_preview(
                lp, os.path.join(args.out, "path_%s.png" % c_identifier(lp.name)))))
        drawn, travel = lp.lengths()
        print("%-10s %4d points  %d stroke%s  drawn %.2f  travel %.2f  -> %s %s"
              % (lp.name, len(lp.points), lp.n_strokes, "" if lp.n_strokes == 1 else "s",
                 drawn, travel,
                 os.path.basename(h), " ".join(extra)))
    write_index_header(paths, args.out, args.index)
    print("wrote %s and laser_path.h to %s" % (args.index, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
