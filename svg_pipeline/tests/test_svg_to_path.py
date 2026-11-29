"""Tests for svg_to_path.py  -  run from the svg_pipeline folder:

    python -m unittest discover -s tests -v
"""
import math
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import svg_to_path as s2p  # noqa: E402

SVG_DIR = os.path.join(ROOT, "svg")


def write_svg(body, viewbox="0 0 100 100"):
    f = tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False)
    f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">%s</svg>' % (viewbox, body))
    f.close()
    return f.name


def seg_lengths(path, beam_on_only=True):
    out = []
    for a, b in zip(path.points, path.points[1:]):
        if beam_on_only and not (b.flags & s2p.LASER_ON):
            continue
        out.append(math.hypot(b.x - a.x, b.y - a.y))
    return out


class LetterTests(unittest.TestCase):
    def setUp(self):
        self.paths = {c: s2p.svg_to_laser_path(os.path.join(SVG_DIR, c + ".svg")) for c in "MXET"}

    def test_stroke_counts(self):
        self.assertEqual({c: p.n_strokes for c, p in self.paths.items()},
                         {"M": 1, "X": 2, "E": 2, "T": 2})

    def test_normalized_to_unit_box(self):
        for c, p in self.paths.items():
            ext = max(max(abs(q.x), abs(q.y)) for q in p.points)
            self.assertAlmostEqual(ext, 1.0, places=9, msg=c)
            self.assertAlmostEqual(p.half_height, 1.0, places=9)

    def test_spacing_never_exceeds_target(self):
        for c, p in self.paths.items():
            self.assertLessEqual(max(seg_lengths(p)), p.spacing + 1e-9, msg=c)

    def test_every_svg_vertex_is_a_sample_and_a_corner(self):
        # M's vertices in normalized coordinates (100x140 grid, content 80x120)
        def n(x, y):
            return ((x - 50) / 60.0, -(y - 70) / 60.0)
        expected = [n(10, 130), n(10, 10), n(50, 80), n(90, 10), n(90, 130)]
        pts = self.paths["M"].points
        for vx, vy in expected:
            hit = [q for q in pts if abs(q.x - vx) < 1e-9 and abs(q.y - vy) < 1e-9]
            self.assertTrue(hit, "vertex (%.3f, %.3f) missing" % (vx, vy))
            if (vx, vy) != expected[0]:
                self.assertTrue(hit[0].flags & s2p.CORNER, "vertex not flagged CORNER")

    def test_flags(self):
        for c, p in self.paths.items():
            starts = [q for q in p.points if q.flags & s2p.STROKE_START]
            self.assertEqual(len(starts), p.n_strokes)
            for q in starts:  # stroke starts are always approached with the beam off
                self.assertFalse(q.flags & s2p.LASER_ON)
            self.assertTrue(p.points[0].flags & s2p.STROKE_START)
            self.assertTrue(p.points[-1].flags & s2p.CORNER)

    def test_svg_y_down_becomes_wall_y_up(self):
        # T's bar is at the top of the SVG (small y) -> must be at +1 on the wall
        bar = [q for q in self.paths["T"].points if q.stroke == 0]
        self.assertTrue(all(abs(q.y - 1.0) < 1e-9 for q in bar))

    def test_greedy_order_shortens_travel(self):
        x_keep = s2p.svg_to_laser_path(os.path.join(SVG_DIR, "X.svg"), reorder=False)
        self.assertLess(self.paths["X"].lengths()[1], x_keep.lengths()[1])

    def test_scaled_mm(self):
        pts = self.paths["E"].scaled(height_mm=300)
        ys = [y for _, y, _ in pts]
        self.assertAlmostEqual(max(ys) - min(ys), 300.0, places=6)


class CurveAndParserTests(unittest.TestCase):
    def test_circle_uniform_and_on_curve(self):
        f = write_svg('<circle cx="50" cy="50" r="40" fill="none" stroke="black"/>')
        p = s2p.svg_to_laser_path(f, spacing=0.05)
        for q in p.points:  # normalized circle radius is exactly 1
            self.assertAlmostEqual(math.hypot(q.x, q.y), 1.0, places=6)
        L = seg_lengths(p)
        mean = sum(L) / len(L)
        # chords of equal arcs are equal: spread should be tiny
        self.assertLess((max(L) - min(L)) / mean, 1e-4)
        self.assertGreater(p.solver["solves"], 0)
        self.assertLessEqual(p.solver["max_iters"], 8)

    def test_cubic_equal_arc_length(self):
        f = write_svg('<path d="M10 90 C 10 10, 90 10, 90 90" fill="none" stroke="black"/>')
        p = s2p.svg_to_laser_path(f, spacing=0.02)
        L = seg_lengths(p)
        mean = sum(L) / len(L)
        self.assertLess((max(L) - min(L)) / mean, 2e-3)
        self.assertLess(p.solver["max_residual"], 1e-8)

    def test_arc_command_matches_circle(self):
        f1 = write_svg('<path d="M90 50 A40 40 0 1 1 10 50 A40 40 0 1 1 90 50"/>')
        p = s2p.svg_to_laser_path(f1)
        for q in p.points:
            self.assertAlmostEqual(math.hypot(q.x, q.y), 1.0, places=6)

    def test_compact_arc_flags(self):
        segs = s2p.parse_path_d("M0 0a10 10 0 0110 10")[0]
        self.assertIsInstance(segs[0], s2p.EllipticalArc)
        x, y = segs[0].point(1.0)
        self.assertAlmostEqual(x, 10)
        self.assertAlmostEqual(y, 10)

    def test_relative_hv_and_implicit_lineto(self):
        sp = s2p.parse_path_d("m10,10 20,0 v20 h-20 z")
        self.assertEqual(len(sp), 1)
        ends = [seg.point(1.0) for seg in sp[0]]
        self.assertEqual(ends, [(30, 10), (30, 30), (10, 30), (10, 10)])

    def test_transforms_are_applied(self):
        plain = s2p.svg_to_laser_path(write_svg('<path d="M0 0 L 10 0 L 10 20"/>'))
        moved = s2p.svg_to_laser_path(write_svg(
            '<g transform="translate(40 7) rotate(90)"><path transform="scale(2)" d="M0 0 L 5 0 L 5 10"/></g>'))
        # SVG rotate(90) maps (x, y) -> (-y, x) in y-down coordinates, i.e.
        # (X, Y) -> (Y, -X) in wall (y-up) coordinates.  Normalization removes
        # the translation and scale.
        self.assertEqual(len(plain.points), len(moved.points))
        for a, b in zip(plain.points, moved.points):
            self.assertAlmostEqual(b.x, a.y, places=9)
            self.assertAlmostEqual(b.y, -a.x, places=9)

    def test_hidden_and_defs_ignored(self):
        f = write_svg('<defs><path d="M0 0 L 99 99"/></defs>'
                      '<path style="display:none" d="M0 0 L 50 0"/>'
                      '<line x1="10" y1="10" x2="20" y2="10"/>')
        p = s2p.svg_to_laser_path(f)
        self.assertEqual(p.n_strokes, 1)

    def test_simpson_exact_for_cubic(self):
        self.assertAlmostEqual(s2p.simpson(lambda x: x ** 3 - 2 * x, 0, 2, n=2), 0.0, places=12)


class WriterTests(unittest.TestCase):
    def test_headers_written(self):
        out = tempfile.mkdtemp()
        rc = s2p.main([os.path.join(SVG_DIR, c + ".svg") for c in "MXET"] + ["--out", out, "--csv"])
        self.assertEqual(rc, 0)
        for name in ["laser_path.h", "laser_paths.h", "path_M.h", "path_T.csv"]:
            self.assertTrue(os.path.exists(os.path.join(out, name)), name)
        with open(os.path.join(out, "path_M.h")) as fh:
            txt = fh.read()
        self.assertIn("PROGMEM", txt)
        self.assertIn("static const LaserPath PATH_M", txt)


if __name__ == "__main__":
    unittest.main()
